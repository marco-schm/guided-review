"""Fixed hardware VM profiles. Inputs can select a language, never a host command."""
import hashlib
import os
import platform
import struct
import subprocess
import threading
import zlib
from dataclasses import dataclass
from pathlib import Path

from ramdisk import pack

HERE = Path(__file__).resolve().parent
OUTPUT_LIMIT = 8192
KERNELS = "https://dl-cdn.alpinelinux.org/alpine/v3.25/releases/{}/netboot-3.25.1/vmlinuz-virt"


@dataclass(frozen=True)
class Runtime:
    platform: str
    kernel_hash: str
    python: str
    node: str


RUNTIMES = {
    "aarch64": Runtime(
        "linux/arm64",
        "76c75d9e2f489ff3616ab70108891d4a5966e5dd96065a4bd17f0738c213e85a",
        "docker.io/library/python@sha256:62dfff558065d2b648ff3cf8e22c3222b92f21d68006d2f3b6e3201260407f14",
        "docker.io/library/node@sha256:f07ae5cb45e7dbdbeca2aaf75785dc05ca94df420a3ad73d62801574e673e962",
    ),
    "x86_64": Runtime(
        "linux/amd64",
        "e0d2b6564c86a6979191387635e362b980ae948046dc0e4c85112064245adea2",
        "docker.io/library/python@sha256:8c37df459620ab644e3142a181e01740087b8ad1b0fe52b82529949098fb8e10",
        "docker.io/library/node@sha256:b68355f52e69a1401b0dfa53f8655f4fe906cf92729e6a5a4b25966de109c975",
    ),
}


def installed(name):
    # Never resolve executables relative to the project being reviewed.
    executable = name + ".exe" if os.name == "nt" else name
    for folder in os.get_exec_path():
        if not os.path.isabs(folder):
            continue
        path = Path(folder) / executable
        if path.is_file() and os.access(path, os.X_OK) and path.parent.resolve() != Path.cwd():
            return str(path)
    raise ValueError(f"Missing trusted {name} executable")


def profile(system, machine):
    arch = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine.lower(), machine.lower())
    if system == "Darwin" and arch == "aarch64":
        return "apple", arch
    if system == "Linux" and arch in RUNTIMES:
        return "kvm", arch
    if system == "Windows" and arch == "x86_64":
        return "whpx", arch
    raise ValueError("No supported hardware VM on this platform")


def whpx_available():
    import ctypes

    whp = ctypes.WinDLL("WinHvPlatform.dll", winmode=0x800)  # System32 only
    present, written = ctypes.c_int(), ctypes.c_uint()
    status = whp.WHvGetCapability(0, ctypes.byref(present), ctypes.sizeof(present),
                                 ctypes.byref(written))
    return status == 0 and written.value == ctypes.sizeof(present) and bool(present.value)


def detect():
    kind, arch = profile(platform.system(), platform.machine())
    qemu = None
    if kind == "apple":
        if not all(Path(p).is_file() for p in ("/usr/bin/swiftc", "/usr/bin/codesign")):
            raise ValueError("Apple command line tools unavailable")
        subprocess.check_output(["/usr/bin/xcode-select", "-p"], timeout=8)
    else:
        qemu = installed("qemu-system-" + arch)
        if kind == "kvm" and not os.access("/dev/kvm", os.R_OK | os.W_OK):
            raise ValueError("KVM unavailable")
        if kind == "whpx" and not whpx_available():
            raise ValueError("Windows Hypervisor Platform unavailable")
        accelerators = subprocess.check_output([qemu, "-accel", "help"], timeout=8)
        if kind.encode() not in accelerators.split():
            raise ValueError(f"QEMU lacks {kind} support")
    if kind == "whpx":
        try:
            crane = installed("crane")
        except ValueError:
            pass
        else:
            return Backend(kind, arch, qemu, installed("curl"), None, crane)
    docker = installed("docker")
    if subprocess.check_output([docker, "version", "--format", "{{.Server.Os}}"],
                               timeout=15).strip() != b"linux":
        raise ValueError("A running Linux Docker engine is required")
    return Backend(kind, arch, qemu, installed("curl"), docker)


@dataclass(frozen=True)
class Backend:
    kind: str
    arch: str
    qemu: str | None
    curl: str
    docker: str | None
    crane: str | None = None

    @property
    def images(self):
        return RUNTIMES[self.arch]

    def download(self, url, limit):
        # Fixed HTTPS endpoints. Never follow redirects or load a curl config.
        return subprocess.check_output([
            self.curl, "-qfsS", "--proto", "=https", "--max-time", "60",
            "--max-filesize", str(limit), "--globoff", url,
        ], timeout=65)

    def export_image(self, folder, image, target):
        # Only export stopped, pinned images. No project input enters Docker.
        platform_arg = "--platform=" + self.images.platform
        if self.crane:
            subprocess.run([self.crane, "export", platform_arg, image, target],
                           cwd=folder, check=True, timeout=180)
            return
        subprocess.run([self.docker, "pull", platform_arg, image],
                       check=True, stdout=subprocess.DEVNULL, timeout=180, cwd=folder)
        cid = subprocess.check_output([
            self.docker, "create", platform_arg, "--network=none", image, "/bin/true",
        ], text=True, timeout=30, cwd=folder).strip()
        try:
            with (folder / target).open("xb") as out:
                subprocess.run([self.docker, "export", cid], stdout=out, check=True,
                               timeout=60, cwd=folder)
        finally:
            subprocess.run([self.docker, "rm", cid], stdout=subprocess.DEVNULL,
                           check=True, timeout=30, cwd=folder)

    def prepare(self, folder, runtime):
        if self.kind == "apple":
            subprocess.run(["/usr/bin/swiftc", HERE / "boot.swift", "-o", folder / "boot"],
                           check=True, timeout=120, cwd=folder)
            subprocess.run(["/usr/bin/codesign", "-s", "-", "-f", "--entitlements",
                            HERE / "guest.plist", folder / "boot"], check=True, timeout=30, cwd=folder)
        kernel = self.download(KERNELS.format(self.arch), 16 << 20)
        if hashlib.sha256(kernel).hexdigest() != self.images.kernel_hash:
            raise ValueError("Unexpected kernel digest")
        if self.arch == "aarch64":
            # Alpine distributes its arm64 kernel as an EFI zboot image.
            offset, length = struct.unpack_from("<II", kernel, 8)
            kernel = zlib.decompress(kernel[offset:offset + length], wbits=31)
            if kernel[56:60] != b"ARMd":
                raise ValueError("Unexpected kernel format")
        (folder / "Image").write_bytes(kernel)
        self.export_image(folder, self.images.python, "runtime.tar")
        if runtime == "node":
            self.export_image(folder, self.images.node, "node.tar")
        elif runtime != "python":
            self.export_image(folder, runtime, "tools.tar")

    def command(self, folder):
        memory = "3072" if (folder / "tools.tar").exists() else "768"
        if self.kind == "apple":
            return [folder / "boot", folder / "Image", folder / "guest.cpio", memory]
        arm = self.arch == "aarch64"
        console = "ttyAMA0" if arm else "ttyS0"
        return [
            self.qemu, "-no-user-config", "-nodefaults",
            "-machine", "virt" if arm else "q35", "-accel", self.kind,
            *(["-cpu", "host"] if self.kind == "kvm" else []),
            "-smp", "1", "-m", memory + "M", "-no-reboot", "-display", "none",
            "-monitor", "none", "-nic", "none", "-serial", "stdio",
            "-kernel", "Image", "-initrd", "guest.cpio",
            "-append", f"console={console} loglevel=0 panic=-1 rootfstype=ramfs rdinit=/init",
        ]

    def run(self, folder, runtime, probe, snapshot, revision):
        pack(folder, runtime, probe, snapshot, revision)
        # WHPX loads large compiler images slowly on nested Windows hosts.
        # The guest CPU budget for the probe is independent of this boot deadline.
        timeout = 60 if self.kind == "whpx" and runtime not in ("python", "node") else 20
        return capture(self.command(folder), folder, timeout=timeout)


def capture(command, folder, timeout=20, *, limit=OUTPUT_LIMIT):
    # Windows pipes cannot be polled with select(). Kill the VM on overrun
    # even if it never writes to the serial port.
    env = {"SystemRoot": os.environ["SystemRoot"]} if os.name == "nt" else {}
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, env=env, cwd=folder) as child:
        timer = threading.Timer(timeout, child.kill)
        timer.start()
        try:
            output = child.stdout.read(limit + 1)
            if len(output) > limit:
                raise ValueError("Guest output exceeded the limit")
            if child.wait() != 0:
                raise ValueError("VM failed or timed out")
            return output
        finally:
            timer.cancel()
            if child.poll() is None:
                child.kill()
            timer.join()
