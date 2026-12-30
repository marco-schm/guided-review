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


def fixture(revision, value):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.comment = revision.encode()
        archive.writestr(f"sample-{revision}/value.json", json.dumps(value))
    return data.getvalue()


def check(vm, folder, runtime, probe):
    vm.prepare(folder, runtime)
    for value, sha in ((1, "a" * 40), (2, "b" * 40)):
        result = vm.run(folder, runtime, probe, fixture(sha, value), sha)
        assert compare.decode(result, ["value", "fresh"]) == {"value": value, "fresh": True}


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
assert not work.exists()
print(f"Verified Python, Node.js, clean guest state and cleanup on {vm.kind}/{vm.arch}.")
