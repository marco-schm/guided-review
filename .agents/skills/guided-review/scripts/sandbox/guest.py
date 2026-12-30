"""Runs only inside the Linux guest. Never import or parse PR files on the host."""
import os
import subprocess
import sys
import zipfile
from pathlib import Path


def drop_privileges():
    import resource

    for kind, limit in (
        (resource.RLIMIT_NPROC, 32),
        (resource.RLIMIT_NOFILE, 96),
        (resource.RLIMIT_CPU, 6),
        (resource.RLIMIT_FSIZE, 16 << 20),
        (resource.RLIMIT_CORE, 0),
    ):
        resource.setrlimit(kind, (limit, limit))
    os.setgroups([])
    os.setgid(65534)
    os.setuid(65534)
    if os.getuid() != 65534 or os.listdir("/sys/class/net") != ["lo"]:
        raise RuntimeError("Unexpected guest configuration")


def unpack(archive, revision, root):
    if archive.comment != revision:
        raise ValueError("Wrong revision")
    entries = archive.infolist()
    if not entries or len(entries) > 16000:
        raise ValueError("Unsupported archive size")
    prefix = entries[0].filename.split("/")[0]
    if not prefix.endswith("-" + revision.decode("ascii")):
        raise ValueError("Wrong root")
    total = 0
    for item in entries:
        name, sep, relative = item.filename.partition("/")
        if not sep or name != prefix or "\\" in relative:
            raise ValueError("Invalid archive layout")
        if item.is_dir():
            continue
        if any(part in ("", ".", "..") for part in relative.split("/")):
            raise ValueError("Invalid archive path")
        # No symlinks, special files, owners or executable bits are restored.
        if (item.external_attr >> 16) & 0o170000 not in (0, 0o100000):
            raise ValueError("Unsupported archive entry")
        total += item.file_size
        if total > 96 << 20 or item.file_size > 16 << 20:
            raise ValueError("Source exceeds guest budget")
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as out:
            out.write(archive.read(item))


def main():
    debug = None
    if Path("/debug.json").exists():
        import json
        debug = json.loads(Path("/debug.json").read_bytes())
        if debug["live"]:
            # Preserve DAP byte counts, CRLF framing and both directions of the console.
            import tty
            tty.setraw(0)
    shell = Path("/tools").is_dir()
    if shell:
        # Load the bootstrap dependencies before leaving the Python root.
        import encodings.cp437
        import resource

        for name in ("dev", "proc", "sys"):
            subprocess.run(["/bin/mount", "-o", "bind", "/" + name, "/tools/" + name], check=True)
        os.chroot("/tools")
        os.chdir("/")
    drop_privileges()
    root = Path("/tmp/source")
    root.mkdir()
    with zipfile.ZipFile("/source.zip") as archive:
        unpack(archive, Path("/revision").read_bytes(), root)
    if shell:
        command = ["/bin/sh", "-eu", "/probe.sh"]
    elif Path("/probe.mjs").exists():
        command = ["/usr/local/bin/node", "--max-old-space-size=128", "/probe.mjs"]
    else:
        command = [sys.executable, "-I", "-S", "-B", "-c",
                   "import runpy,sys; sys.path[:0]=['/tmp/source/src','/tmp/source']; "
                   "runpy.run_path('/probe.py',run_name='__main__')"]
    print("READY", sys.version.split()[0], os.uname().release)
    if debug:
        # Read only requested ranges from the unpacked revision, before running the probe.
        excerpts = []
        for site in debug["sites"]:
            lines = (root / site["file"]).read_text(encoding="utf-8").splitlines()
            start = site["first"] - 1
            excerpts.append(lines[start:start + site["count"]])
        data = json.dumps(excerpts, ensure_ascii=True)
        if len(data) > 65536:
            raise ValueError("Excerpt too large")
        print(data, flush=True)
    status = subprocess.run(command, cwd=root, env={"PATH": "/usr/local/bin:/usr/bin:/bin",
                            "HOME": "/tmp", "LANG": "C.UTF-8", "TZ": "UTC"},
                            stderr=subprocess.DEVNULL).returncode
    print("DONE" if status == 0 else "FAILED")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("SETUP_FAILED")
