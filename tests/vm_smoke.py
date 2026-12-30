"""Optional end-to-end VM checks using only synthetic review inputs."""
import io
import json
import sys
import tempfile
import zipfile
from pathlib import Path

if sys.argv[1:] != ["--requested"] or not sys.flags.isolated or not __debug__:
    sys.exit("Run python3 -I -B tests/vm_smoke.py --requested with assertions enabled")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".agents/skills/guided-review/scripts/sandbox"))
import backend
import compare


JDK = "docker.io/library/eclipse-temurin@sha256:163b4478e9f04b27dfa6e0c598fe27727b7bf79b75acd2638cff9d264c258735"
RUST = "docker.io/library/rust@sha256:8d4d01b8a90fa378730b35ca7a07c6dae02c95a3b4ca5e4905807206f26ae997"


def fixture(revision, value):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.comment = revision.encode()
        archive.writestr(f"sample-{revision}/value.json", json.dumps(value))
    return data.getvalue()


def check(vm, folder, runtime, probe):
    print(f"Preparing {runtime} on {vm.kind}/{vm.arch}", flush=True)
    vm.prepare(folder, runtime)
    for value, sha in ((1, "a" * 40), (2, "b" * 40)):
        result = vm.run(folder, runtime, probe, fixture(sha, value), sha)
        assert compare.decode(result, ["value", "fresh"]) == {"value": value, "fresh": True}
        print(f"Verified snapshot {value} in a clean VM.", flush=True)


vm = backend.detect()
with tempfile.TemporaryDirectory(prefix="guided-smoke-") as directory:
    work = Path(directory)
    with tempfile.TemporaryDirectory(dir=work) as python:
        check(vm, Path(python), "python", b"""
import json
from pathlib import Path
marker = Path('/tmp/marker')
fresh = not marker.exists()
marker.touch()
print(json.dumps(dict(value=json.loads(Path('value.json').read_text()), fresh=fresh)))
""")
    with tempfile.TemporaryDirectory(dir=work) as node:
        check(vm, Path(node), "node", b"""
import {existsSync, readFileSync, writeFileSync} from 'node:fs'
const fresh = !existsSync('/tmp/marker')
writeFileSync('/tmp/marker', 'ok')
console.log(JSON.stringify({value: JSON.parse(readFileSync('value.json', 'utf8')), fresh}))
""")
    with tempfile.TemporaryDirectory(dir=work) as tools:
        check(vm, Path(tools), JDK, br"""
cat > Probe.java <<'JAVA'
import java.nio.file.*;
class Probe {
    public static void main(String[] args) throws Exception {
        Path marker = Path.of("/tmp/marker");
        boolean fresh = Files.notExists(marker);
        Files.createFile(marker);
        System.out.printf("{\"value\":%s,\"fresh\":%b}%n", Files.readString(Path.of("value.json")), fresh);
    }
}
JAVA
/opt/java/openjdk/bin/javac -J-Xmx96m Probe.java
/opt/java/openjdk/bin/java -Xmx96m Probe
""")
    with tempfile.TemporaryDirectory(dir=work) as tools:
        check(vm, Path(tools), RUST, br"""
cat > probe.rs <<'RUST'
use std::fs;
fn main() {
    let v = fs::read_to_string("value.json").unwrap();
    let fresh = !std::path::Path::new("/tmp/marker").exists();
    fs::write("/tmp/marker", "ok").unwrap();
    println!("{{\"value\":{},\"fresh\":{}}}", v, fresh);
}
RUST
/usr/local/rustup/toolchains/*/bin/rustc probe.rs -o probe
./probe
""")
assert not work.exists()
print(f"Verified Python, Node.js, Java, Rust, clean guest state and cleanup on {vm.kind}/{vm.arch}.")
