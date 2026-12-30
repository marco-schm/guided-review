"""One reviewer-requested behavioral comparison in two disposable guests."""
import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import backend as vm

PR = re.compile(r"https://github\.com/([a-zA-Z0-9-]+/[\w.-]+)/pull/([1-9]\d{0,9})/?", re.ASCII)
SHA = re.compile("[0-9a-f]{40}")
CASE = re.compile("[a-zA-Z][a-zA-Z0-9_-]{0,47}")
PROBE_LIMIT = 16384


def arguments(argv, *, debugger=False):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--requested", action="store_true", required=True,
                        help="Only after the reviewer directly requested this execution")
    parser.add_argument("--pr", required=True, help="Canonical public GitHub PR URL")
    parser.add_argument("--base", required=True, help="Reviewed base tip SHA")
    parser.add_argument("--head", required=True, help="Reviewed head SHA")
    runtime = parser.add_mutually_exclusive_group(required=True)
    runtime.add_argument("--runtime", choices=["python", "node"])
    runtime.add_argument("--image", help="Digest-pinned Docker Official Image for a guest shell probe")
    parser.add_argument("--case", required=True, action="append", dest="cases",
                        help="Name of an expected observation. Repeat for controls.")
    if debugger:
        parser.add_argument("--view-requested", action="store_true", required=True)
        parser.add_argument("--mode", choices=["record", "live"], required=True)
        parser.add_argument("--side", choices=["base", "head"])
    args = parser.parse_args(argv)
    if debugger and ((args.mode == "live") != bool(args.side) or
                     args.mode == "live" and len(args.cases) != 1):
        parser.error("Live requires one case and --side. Recording compares both sides.")
    if args.image is not None:
        if not re.fullmatch(r"docker[.]io/library/[a-z0-9][a-z0-9-]{0,62}@sha256:[a-f0-9]{64}", args.image):
            parser.error("Use a Docker Official Image pinned by its full SHA-256 digest")
        args.runtime = args.image
    match = PR.fullmatch(args.pr)
    if not match or match[1].split("/")[1] in (".", ".."):
        parser.error("Expected https://github.com/owner/repo/pull/number")
    args.repo, args.number = match.groups()
    if not SHA.fullmatch(args.base) or not SHA.fullmatch(args.head):
        parser.error("Supply full base and head commit IDs")
    if (len(args.cases) > 16 or len(set(args.cases)) != len(args.cases)
            or not all(CASE.fullmatch(name) for name in args.cases)):
        parser.error("Supply up to 16 distinct case names")
    return args


def check_tips(args, fetch):
    meta = json.loads(fetch(f"https://api.github.com/repos/{args.repo}/pulls/{args.number}", 2 << 20))
    if (meta["base"]["sha"], meta["head"]["sha"]) != (args.base, args.head):
        raise ValueError("Revision changed. Revisit the review before requesting another run.")


def merge_base(args, fetch):
    url = f"https://api.github.com/repos/{args.repo}/compare/{args.base}...{args.head}?per_page=1"
    metadata = json.loads(fetch(url, 8 << 20))
    sha = metadata["merge_base_commit"]["sha"]
    if not SHA.fullmatch(sha) or metadata["base_commit"]["sha"] != args.base:
        raise ValueError("Could not establish the merge base")
    return sha


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate observation key")
    return result


def scalar(value):
    if isinstance(value, str):
        return len(value) <= 512
    if isinstance(value, float):
        return math.isfinite(value)
    return value is None or isinstance(value, (int, bool))


def decode(output, cases):
    # Reject partial, noisy or failed runs. Never echo raw guest logs or errors.
    lines = output.replace(b"\r\r\n", b"\n").splitlines()
    if lines == [b"SETUP_FAILED"]:
        raise ValueError("Guest could not load the snapshot or verify isolation")
    if lines and lines[-1] == b"FAILED":
        raise ValueError("Probe failed in guest. Check the probe and runtime requirements.")
    if (len(lines) != 3 or lines[0] != b"READY 3.12.16 7.3.9-0-virt"
            or lines[-1] != b"DONE" or len(output) > vm.OUTPUT_LIMIT):
        raise ValueError("Missing or unexpected guest output")
    rows = json.loads(lines[1].decode("utf-8"), object_pairs_hook=unique_object)
    if not isinstance(rows, dict) or set(rows) != set(cases):
        raise ValueError("Observation names do not match the requested cases")
    for value in rows.values():
        if isinstance(value, list) and 1 <= len(value) <= 16 and all(map(scalar, value)):
            continue
        if not scalar(value):
            raise ValueError("Expected bounded scalar observations or short lists of scalars")
    return rows


def compare(args, probe, folder, backend):
    if not probe.strip() or len(probe) > PROBE_LIMIT or b"\0" in probe:
        raise ValueError("Supply one nonempty probe of at most 16 KiB on stdin")
    probe.decode("utf-8")
    check_tips(args, backend.download)
    revisions = {"base": merge_base(args, backend.download), "head": args.head}
    backend.prepare(folder, args.runtime)
    observations = {}
    digests = {}
    for label, sha in revisions.items():
        url = f"https://codeload.github.com/{args.repo}/zip/{sha}"
        snapshot = backend.download(url, 16 << 20)
        if not snapshot or len(snapshot) > 16 << 20:
            raise ValueError("Unsupported snapshot size")
        digests[label] = hashlib.sha256(snapshot).hexdigest()
        result = backend.run(folder, args.runtime, probe, snapshot, sha)
        observations[label] = decode(result, args.cases)
    check_tips(args, backend.download)
    # Compare JSON types too. Python's normal equality equates True with 1.
    changed = [key for key in args.cases if json.dumps(observations["base"][key])
               != json.dumps(observations["head"][key])]
    return {
        "pr": args.pr, "base_tip": args.base, "revisions": revisions,
        "archive_sha256": digests, "probe_sha256": hashlib.sha256(probe).hexdigest(),
        "backend": backend.kind, "arch": backend.arch,
        "runtime": "shell" if args.image else args.runtime,
        "image": args.image or (backend.images.node if args.runtime == "node" else backend.images.python),
        "guest_image": backend.images.python, "kernel_sha256": backend.images.kernel_hash,
        "observations": observations, "changed": changed,
    }


def main():
    args = arguments(sys.argv[1:])
    if not sys.flags.isolated:
        sys.exit("Use Python isolated mode (-I).")
    if sys.stdin.isatty():
        sys.exit("Pipe a single coach-authored probe to stdin.")
    probe = sys.stdin.buffer.read(PROBE_LIMIT + 1)
    backend = vm.detect()
    root = Path(tempfile.gettempdir()).resolve()
    if any((path / ".git").exists() for path in (root, *root.parents)):
        sys.exit("Temporary output must be outside the checkout.")
    with tempfile.TemporaryDirectory(prefix="guided-vm-", dir=root) as tmp:
        report = compare(args, probe, Path(tmp), backend)
    print(json.dumps(report, ensure_ascii=True, allow_nan=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError, KeyError, TypeError, RecursionError) as error:
        # Keep diagnostic strings controlled by the runner, never by a guest.
        reason = str(error) if type(error) is ValueError else type(error).__name__
        sys.exit("Comparison inconclusive. " + reason)
