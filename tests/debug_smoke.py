"""Opt-in real VM test, using a local synthetic change and an in-guest DAP test peer."""
import io
import json
import sys
import tempfile
import zipfile
from pathlib import Path

if sys.argv[1:] != ["--requested"] or not sys.flags.isolated or not __debug__:
    sys.exit("Run python3 -I -B tests/debug_smoke.py --requested with assertions enabled")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".agents/skills/guided-review/scripts/sandbox"))
import debug

# Both observations come from calling a function in the guest snapshot.
RECORD = b"""
import json, example
value = example.size(0)
frame = dict(site=0, line=2, name="size", vars=[dict(name="value", value=value)])
print(json.dumps({"zero":[dict(point="return", frames=[frame])]}))
"""
# Minimal synchronous DAP peer. The line events and local values are from CPython.
ADAPTER = br"""
import json, sys, example
seq = 0
def send(**msg):
    global seq
    seq += 1
    raw = json.dumps(dict(seq=seq, **msg)).encode()
    sys.stdout.buffer.write(b"Content-Length: %d\r\n\r\n" % len(raw) + raw)
    sys.stdout.buffer.flush()

def loop(frame=None):
    points = []
    while True:
        reader = sys.stdin.buffer
        length = int(reader.readline().split()[1])
        reader.readline()
        req = json.loads(reader.read(length))
        cmd, args = req["command"], req["arguments"]
        body = {}
        if cmd == "initialize":
            body = {"supportsConfigurationDoneRequest":True}
        if cmd == "setBreakpoints":
            points = args["breakpoints"]
            body = {"breakpoints":[dict(p, verified=True) for p in points]}
        if cmd == "stackTrace":
            body = {"stackFrames":[dict(id=1, name=frame.f_code.co_name,
                source=dict(path=frame.f_code.co_filename), line=frame.f_lineno)]}
        if cmd == "scopes":
            body = {"scopes":[dict(name="Locals", variablesReference=1)]}
        if cmd == "variables":
            body = {"variables":[dict(name=k,value=repr(v),variablesReference=0)
                                for k,v in frame.f_locals.items()]}
        send(type="response", success=True, command=cmd, request_seq=req["seq"], body=body)
        if cmd == "launch":
            send(type="event",event="initialized")
        if cmd in ("configurationDone", "next", "continue"):
            return [x["line"] for x in points],cmd
points, cmd = loop()
def trace(frame, event, arg):
    global points, cmd
    if frame.f_code is example.size.__code__ and event=="line" and (
            cmd=="next" or frame.f_lineno in points):
        send(type="event",event="stopped",body=dict(threadId=1,reason="breakpoint"))
        points,cmd=loop(frame)
    return trace
sys.settrace(trace)
example.size(0)
sys.settrace(None)
send(type="event",event="terminated")
"""


def fixture(sha, fallback):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.comment = sha.encode()
        archive.writestr(f"sample-{sha}/example.py",
                         f"def size(n):\n    result = n or {fallback}\n    return result\n")
    return data.getvalue()


vm = debug.backend.detect()
with tempfile.TemporaryDirectory(prefix="debug-smoke-") as directory:
    work = Path(directory)
    plan = dict(sites=[dict(file="example.py", first=1, count=3)], adapter="test",
                breakpoints=[dict(site=0, line=2)], launch={})
    vm.prepare(work, "python")
    for sha, fallback in (("a"*40, 20), ("b"*40, 0)):
        archive = fixture(sha, fallback)
        trace = debug.record(vm, work, "python", RECORD, archive, sha, plan, ["zero"])
        assert trace["traces"]["zero"][0]["frames"][0]["vars"][0]["value"] == fallback
        print("Recorded", fallback, flush=True)
    with debug.interactive(vm, work, "python", ADAPTER, archive, sha, plan) as (client, child):
        state = debug.bounded(child, 60, client.launch, plan)
        assert state["frames"][0]["line"] == 2
        print("Paused", state, flush=True)
        state = debug.bounded(child, 15, client.action, dict(
            action="next", version=state["version"], breakpoints=[]))
        assert state["frames"][0]["line"] == 3
        assert state["frames"][0]["vars"][1] == {"name": "result", "value": "0"}
        done = debug.bounded(child, 15, client.action, dict(
            action="continue", version=state["version"], breakpoints=[]))
        assert done["finished"]
        print("Verified live stepping on", vm.kind)
