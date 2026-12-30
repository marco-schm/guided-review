"""Review one case live in a VM or record a paired trace. Source mode never boots."""
import argparse
import hashlib
import json
import os
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import backend
import compare
import dap
import inspection as ui
import ramdisk


def pack(folder, runtime, probe, snapshot, revision, plan, live):
    options = dict(live=live, sites=plan["sites"])
    ramdisk.pack(folder, runtime, probe, snapshot, revision, debug=json.dumps(options).encode())


def record(vm, folder, runtime, probe, snapshot, revision, plan, cases):
    pack(folder, runtime, probe, snapshot, revision, plan, False)
    raw = backend.capture(vm.command(folder), folder, timeout=60, limit=ui.LIMIT)
    return ui.decode(raw, cases, plan["sites"])


@contextmanager
def interactive(vm, folder, runtime, probe, snapshot, revision, plan):
    pack(folder, runtime, probe, snapshot, revision, plan, True)
    command = vm.command(folder)
    if vm.kind == "apple":
        command.append("--live")
    env = {"SystemRoot": os.environ["SystemRoot"]} if os.name == "nt" else {}
    with subprocess.Popen(command, cwd=folder, env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
        deadline = threading.Timer(900, child.kill)
        deadline.start()
        try:
            yield dap.Client(child.stdout, child.stdin), child
        finally:
            deadline.cancel()
            if child.poll() is None:
                child.kill()
            child.wait()
            deadline.join()


def bounded(child, seconds, fn, *args):
    timer = threading.Timer(seconds, child.kill)
    timer.start()
    try:
        return fn(*args)
    finally:
        timer.cancel()
        timer.join()


class LocalServer(HTTPServer):
    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(3)
        return sock, addr


def serve(data, client, child):
    token = secrets.token_urlsafe(32)
    end = time.monotonic() + 180

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def respond(self, content, kind):
            self.send_response(200)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):
            if self.path != "/" or self.headers.get("Host") != host:
                return self.send_error(404)
            self.respond(ui.page({"mode": "live"}), "text/html")

        def do_POST(self):
            nonlocal end
            if (self.path != "/session" or self.headers.get("Host") != host or
                    self.headers.get("Origin") != "http://" + host or
                    self.headers.get("Content-Type") != "application/json" or
                    self.headers.get("Authorization") != "Bearer " + token):
                return self.send_error(403)
            try:
                size = int(self.headers["Content-Length"])
                ui.number(size, 4096)
                request = ui.loads(self.rfile.read(size))
                action = request["action"]
                end = time.monotonic() + 180
                if action == "stop":
                    end = 0
                    result = {"finished": True}
                elif action == "open":
                    result = data
                else:
                    result = bounded(child, 15, client.action, request)
                    if "frames" in result:
                        data["state"] = result
                        data["breakpoints"] = client.points
                    if result.get("finished"):
                        end = 0
                self.respond(json.dumps(result, allow_nan=False).encode(), "application/json")
            except Exception:
                end = 0
                self.send_error(400, "Session ended. Debugger result unavailable.")

    with LocalServer(("127.0.0.1", 0), Handler) as server:
        server.timeout = 1
        host = "127.0.0.1:" + str(server.server_port)
        print("http://" + host + "/#" + token, flush=True)
        while child.poll() is None and time.monotonic() < end:
            server.handle_request()


def execute(args, plan, probe, folder, vm):
    if args.mode == "record":
        ui.require(all(stop["case"] in args.cases for stop in plan.get("guide", [])))
    compare.check_tips(args, vm.download)
    revisions = dict(base=compare.merge_base(args, vm.download), head=args.head)
    vm.prepare(folder, args.runtime)
    data = dict(mode=args.mode, title=plan["title"], views=plan.get("views", []),
                hint=plan.get("hint"), revisions=revisions, cases=args.cases,
                baseTip=args.base, image=args.image or getattr(vm.images, args.runtime),
                probe=hashlib.sha256(probe).hexdigest(), runs={})
    for side in ([args.side] if args.side else revisions):
        sha = revisions[side]
        archive = vm.download(f"https://codeload.github.com/{args.repo}/zip/{sha}", 16 << 20)
        ui.require(0 < len(archive) <= 16 << 20)
        if args.mode == "record":
            data["runs"][side] = record(vm, folder, args.runtime, probe, archive, sha, plan, args.cases)
        else:
            with interactive(vm, folder, args.runtime, probe, archive, sha, plan) as (client, child):
                state = bounded(child, 75, client.launch, plan)
                ui.require(not state.get("finished"))
                data.update(side=side, sites=client.sites, state=state, guide=plan.get("guide", []),
                            breakpoints=plan["breakpoints"])
                compare.check_tips(args, vm.download)
                serve(data, client, child)
    compare.check_tips(args, vm.download)
    return data


def main():
    if not sys.flags.isolated:
        sys.exit("Use Python isolated mode (-I).")
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--view-requested", required=True, action="store_true")
    parser.add_argument("--mode", required=True, choices=["source", "record", "live"])
    flags, extra = parser.parse_known_args()
    if flags.mode == "source":
        if extra:
            parser.error("Source mode takes no execution arguments.")
    else:
        args = compare.arguments(sys.argv[1:], debugger=True)
    root = Path(tempfile.gettempdir()).resolve()
    if sys.stdin.isatty() or any((p / ".git").exists() for p in (root, *root.parents)):
        sys.exit("Pipe one JSON plan on stdin. The temp directory must be outside a checkout.")
    raw = sys.stdin.buffer.read(ui.LIMIT + 1)
    ui.require(len(raw) <= ui.LIMIT)
    plan = ui.loads(raw)
    probe = ui.validate(plan, flags.mode)
    if flags.mode == "source":
        data = dict(mode="source", title=plan["title"], views=plan.get("views", []),
                    hint=plan.get("hint"), revisions={"source": plan["revision"]},
                    cases=list(plan["traces"]), runs={"source": plan})
    else:
        with tempfile.TemporaryDirectory(prefix="guided-debug-", dir=root) as folder:
            data = execute(args, plan, probe, Path(folder), backend.detect())
    if flags.mode != "live":
        try:
            data["guide"] = ui.bind_guide(plan.get("guide", []), data["runs"])
        except ValueError:
            if flags.mode == "source":
                raise
            # A different control flow can invalidate a prediction without invalidating the trace.
            print("Guide did not match the recorded events. Opening free inspection only.", file=sys.stderr)
        print(ui.save(data, root))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        sys.exit("Debugging inconclusive (" + type(error).__name__ +
                 "). Check revisions, plan, VM, dependencies and adapter support.")
