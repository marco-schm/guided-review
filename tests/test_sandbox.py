"""Offline checks. No external repository, network, hypervisor or Docker required."""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

SANDBOX = Path(__file__).resolve().parents[1] / ".agents/skills/guided-review/scripts/sandbox"
sys.path.insert(0, str(SANDBOX))
import backend
import compare
import guest

TIP, HEAD, COMMON = ("a" * 40, "b" * 40, "c" * 40)
ARGS = ["--pr", "https://github.com/acme/widget/pull/42", "--base", TIP, "--head", HEAD,
        "--runtime", "python", "--case", "target", "--case", "control"]


def response(payload):
    return b"READY 3.12.16 7.3.9-0-virt\r\n" + payload + b"\r\nDONE\r\n"


class FakeVM:
    kind = "kvm"
    arch = "x86_64"
    images = backend.RUNTIMES[arch]

    def __init__(self, stale_at=None):
        self.stale_at = stale_at
        self.checks = 0
        self.runs = []
        self.prepared = False

    def download(self, url, limit):
        if url.endswith("/pulls/42"):
            self.checks += 1
            head = HEAD if self.checks != self.stale_at else "d" * 40
            return json.dumps({"base": {"sha": TIP}, "head": {"sha": head}})
        if "/compare/" in url:
            return json.dumps({"base_commit": {"sha": TIP}, "merge_base_commit": {"sha": COMMON}})
        if url.startswith("https://codeload.github.com/acme/widget/zip/"):
            return url.split("/")[-1].encode()
        raise AssertionError(url)

    def prepare(self, folder, runtime):
        self.prepared = True

    def run(self, folder, runtime, probe, snapshot, revision):
        self.runs.append((runtime, probe, snapshot, revision))
        return response(json.dumps({"target": True if revision == COMMON else 1,
                                    "control": ["constant", None]}).encode())


class SandboxTests(unittest.TestCase):
    def test_explicit_flag_required_before_stdin_or_backend(self):
        for flag in ([], ["--req"], ["--requested=false"]):
            with patch.object(sys, "argv", ["compare.py", *flag, *ARGS]), \
                    patch.object(sys, "stdin", None), patch.object(backend, "detect") as detect, \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                compare.main()
            self.assertEqual(error.exception.code, 2)
            detect.assert_not_called()

    def test_invalid_args(self):
        for key, value in (("--pr", "https://github.com/a/../pull/1"), ("--base", "main"),
                           ("--runtime", "sh"), ("--case", "control")):
            args = ARGS.copy()
            args[args.index(key) + 1] = value
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                compare.arguments(["--requested", *args])

    def test_toolchain_requires_a_pinned_official_image_and_consent(self):
        image = "docker.io/library/rust@sha256:" + "1" * 64
        args = ARGS.copy()
        args[args.index("--runtime")] = "--image"
        i = args.index("python")
        args[i] = image
        for invalid in (args, ["--requested", *args, "--runtime", "node"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                compare.arguments(invalid)
        for ref in ("rust:latest", image[:-1], image.replace("library", "someone"),
                    image.replace("rust", "../rust"), image + " ", "--help"):
            args[i] = ref
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                compare.arguments(["--requested", *args])
        args[i] = image
        vm = FakeVM()
        probe = b"echo guest-only"
        result = compare.compare(compare.arguments(["--requested", *args]), probe, None, vm)
        self.assertEqual(vm.runs, [(image, probe, sha.encode(), sha) for sha in (COMMON, HEAD)])
        self.assertEqual((result["runtime"], result["image"]), ("shell", image))

    def test_windows_exports_linux_files_without_starting_containers(self):
        vm = backend.Backend("whpx", "x86_64", "qemu", "curl", None, "crane.exe")
        with patch.object(subprocess, "run") as run:
            vm.export_image(Path("temp"), vm.images.python, "runtime.tar")
            run.assert_called_once_with(
                ["crane.exe", "export", "--platform=linux/amd64", vm.images.python, "runtime.tar"],
                cwd=Path("temp"), check=True, timeout=180)

    def test_large_whpx_boot_has_a_bounded_allowance(self):
        image = "docker.io/library/rust@sha256:" + "1" * 64
        for kind, runtime, seconds in (("whpx", image, 60), ("whpx", "node", 20), ("kvm", image, 20)):
            vm = backend.Backend(kind, "x86_64", "qemu", "curl", "docker")
            with patch.object(backend, "pack"), patch.object(backend, "capture") as capture:
                vm.run(Path("folder"), runtime, b"probe", b"archive", HEAD)
                self.assertEqual(capture.call_args.kwargs["timeout"], seconds)

    def test_merge_base_same_probe_different_snapshots_and_typed_result(self):
        vm = FakeVM()
        probe = b"opaque input chosen for this case"
        result = compare.compare(compare.arguments(["--requested", *ARGS]), probe, None, vm)
        self.assertEqual(vm.checks, 2)
        self.assertEqual(vm.runs, [("python", probe, sha.encode(), sha) for sha in (COMMON, HEAD)])
        self.assertEqual(result["changed"], ["target"])
        self.assertEqual(result["base_tip"], TIP)
        self.assertEqual(result["revisions"]["base"], COMMON)

    def test_stale_snapshot_before_or_after(self):
        for when in (1, 2):
            vm = FakeVM(stale_at=when)
            with self.assertRaisesRegex(ValueError, "Revision changed"):
                compare.compare(compare.arguments(["--requested", *ARGS]), b"test", None, vm)
            self.assertEqual(vm.prepared, when == 2)
            self.assertEqual(len(vm.runs), 0 if when == 1 else 2)

    def test_bad_probe_rejected_before_fetch(self):
        vm = FakeVM()
        for body in (b"", b"\0", b"x" * 16385, b"\xff"):
            with self.assertRaises(ValueError):
                compare.compare(compare.arguments(["--requested", *ARGS]), body, None, vm)
        self.assertEqual(vm.checks, 0)

    def test_guest_output_requires_complete_and_bounded_evidence(self):
        for data in (b"{}", b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":{}}',
                     b'{"a":1,"b":1}', b'{"a":1}\nextra', b'{"a":"' + b"x" * 513 + b'"}'):
            with self.assertRaises(ValueError):
                compare.decode(response(data), ["a"])
        for output in (b"", b"SETUP_FAILED", response(b'{"a":true}') + b"FAILED\n"):
            with self.assertRaises(ValueError):
                compare.decode(output, ["a"])

    def test_qemu_uses_native_acceleration_without_host_shares_or_network(self):
        for system, machine, accel, arch, model in (
            ("Windows", "AMD64", "whpx", "x86_64", "q35"),
            ("Linux", "x86_64", "kvm", "x86_64", "q35"),
            ("Linux", "arm64", "kvm", "aarch64", "virt"),
        ):
            self.assertEqual(backend.profile(system, machine), (accel, arch))
            vm = backend.Backend(accel, arch, "qemu", "curl", "docker")
            cmd = vm.command(Path("folder"))
            for key, expected in (("-machine", model), ("-accel", accel), ("-nic", "none"),
                                  ("-monitor", "none"), ("-display", "none")):
                self.assertEqual(cmd[cmd.index(key) + 1], expected)
            self.assertIn("-nodefaults", cmd)
            self.assertIn("-no-user-config", cmd)
            self.assertTrue(set(cmd).isdisjoint({"-drive", "-virtfs", "-fsdev", "tcg"}))
        self.assertEqual(backend.profile("Darwin", "arm64"), ("apple", "aarch64"))
        with self.assertRaises(ValueError):
            backend.profile("Linux", "unknown")

    def test_missing_accelerators_never_fall_back(self):
        for kind in ("whpx", "kvm"):
            with patch.object(backend, "profile", return_value=(kind, "x86_64")), \
                    patch.object(backend, "installed", return_value="qemu"), \
                    patch.object(backend, "whpx_available", return_value=False), \
                    patch.object(backend.os, "access", return_value=False), \
                    patch.object(subprocess, "check_output") as run, self.assertRaises(ValueError):
                backend.detect()
            run.assert_not_called()

    def test_bounded_capture_stops_overflow_and_silent_process(self):
        with tempfile.TemporaryDirectory() as folder:
            for code in ("print('x'*20000)", "import time; time.sleep(20)"):
                with self.assertRaises(ValueError):
                    backend.capture([sys.executable, "-I", "-c", code], folder, timeout=1)

    def test_guest_unpacks_only_the_bound_archive(self):
        with tempfile.TemporaryDirectory() as folder, zipfile.ZipFile(io.BytesIO(), "w") as archive:
            root = Path(folder)
            archive.comment = HEAD.encode()
            archive.writestr("lib-" + HEAD + "/src/module.py", b"fixture")
            with self.assertRaises(ValueError):
                guest.unpack(archive, TIP.encode(), root)
            self.assertFalse(any(root.iterdir()))
            guest.unpack(archive, HEAD.encode(), root)
            self.assertEqual((root / "src/module.py").read_bytes(), b"fixture")


if __name__ == "__main__":
    unittest.main()
