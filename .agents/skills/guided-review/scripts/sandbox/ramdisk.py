"""Pack a trusted Linux runtime as a newc initramfs without host extraction."""
import stat
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def pack(folder, runtime, probe, snapshot, revision):
    with (folder / "guest.cpio").open("wb") as out:
        def entry(name, mode, data=b"", major=0, minor=0):
            name = name.encode() + b"\0"
            # newc uses 13 fixed-width hexadecimal fields and four-byte alignment.
            fields = (
                out.tell() + 1, mode, 0, 0, 1, 0, len(data),
                0, 0, major, minor, len(name), 0,
            )
            out.write(b"070701" + b"".join(b"%08x" % v for v in fields))
            for part in (name, data):
                out.write(part)
                out.write(bytes(-out.tell() % 4))

        with tarfile.open(folder / "runtime.tar", "r:") as archive:
            for item in archive:
                name = item.name
                if name.split("/")[0] not in {"bin", "dev", "etc", "lib", "proc", "sbin", "sys", "tmp", "usr"}:
                    continue
                if name.startswith((
                    "dev/", "usr/share/", "usr/local/lib/python3.12/site-packages/",
                    "etc/hosts", "etc/resolv.conf", "etc/hostname",
                )):
                    continue
                if item.isdir():
                    entry(name, stat.S_IFDIR | (0o1777 if name == "tmp" else 0o755))
                elif item.issym():
                    entry(name, stat.S_IFLNK | 0o777, item.linkname.encode())
                elif item.isfile():
                    entry(name, stat.S_IFREG | (item.mode & 0o755), archive.extractfile(item).read())

        if runtime == "node":
            # Use just the interpreter and its Alpine runtime libraries.
            with tarfile.open(folder / "node.tar", "r:") as archive:
                for name in ("usr/local/bin/node", "usr/lib/libatomic.so.1",
                             "usr/lib/libstdc++.so.6", "usr/lib/libgcc_s.so.1"):
                    entry(name, stat.S_IFREG | 0o755, archive.extractfile(name).read())

        entry("dev/console", stat.S_IFCHR | 0o600, b"", 5, 1)
        entry("dev/null", stat.S_IFCHR | 0o666, b"", 1, 3)
        entry("dev/urandom", stat.S_IFCHR | 0o666, b"", 1, 9)
        entry("init", stat.S_IFREG | 0o755, (HERE / "init.sh").read_bytes().replace(b"\r\n", b"\n"))
        entry("guest.py", stat.S_IFREG | 0o444, (HERE / "guest.py").read_bytes())
        entry("probe.mjs" if runtime == "node" else "probe.py", stat.S_IFREG | 0o444, probe)
        entry("revision", stat.S_IFREG | 0o444, revision.encode("ascii"))
        # The host treats the entire source ZIP as one opaque file.
        entry("source.zip", stat.S_IFREG | 0o444, snapshot)
        entry("TRAILER!!!", 0)
        out.write(bytes(-out.tell() % 512))
