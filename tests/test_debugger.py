"""Offline inspector and wire protocol tests. No VM, repository, or network needed."""
import base64
import contextlib
import hashlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/guided-review"
sys.path.insert(0, str(SKILL / "scripts/sandbox"))
import dap
import debug
import inspection

ARGS = ["--view-requested", "--requested", "--mode", "record",
        "--pr", "https://github.com/acme/demo/pull/42", "--base", "a" * 40,
        "--head", "b" * 40, "--runtime", "python", "--case", "write"]
SITES = [dict(file="lib.x", first=12, count=2)]
PLAN = dict(title="Observe one write", sites=SITES, probe="example", adapter="peer",
            launch={}, breakpoints=[dict(site=0, line=12)])
START = b'READY 3.12.16 7.3.9-0-virt\r\n[["a","b"]]\r\n'


def message(**fields):
    data = json.dumps(fields).encode()
    return b"Content-Length: %d\r\n\r\n" % len(data) + data


def reply(seq, cmd, **body):
    return message(type="response", success=True, request_seq=seq, command=cmd, body=body)


def event(name, **body):
    return message(type="event", event=name, body=body)


def trace(**attrs):
    frame = dict(site=0, line=12, name="store", vars=[dict(name="dst", value="A", **attrs)])
    return {"write": [dict(point="before", frames=[frame])]}


def record(entries):
    return START + json.dumps(entries).encode() + b"\r\nDONE\r\n"


class InspectorTests(unittest.TestCase):
    def invoke(self, args, data=None):
        with patch.object(sys, "argv", ["debug.py", *args]), patch.object(sys, "stdin", data), \
                patch.object(debug.backend, "detect", side_effect=AssertionError), \
                contextlib.redirect_stderr(io.StringIO()):
            debug.main()

    def test_both_permissions_before_input_or_provider(self):
        for flag in ["--view-requested", "--requested"]:
            with self.assertRaises(SystemExit):
                self.invoke([a for a in ARGS if a != flag])
        for bad in [ARGS + ["--side", "base"], [a if a != "record" else "live" for a in ARGS],
                    ["--mode", "source", "--view-requested", "--requested"]]:
            with self.assertRaises(SystemExit):
                self.invoke(bad)

    def test_documented_source_example_works_without_a_vm(self):
        guide = (SKILL / "references/debugger.md").read_text(encoding="utf-8")
        plan = json.loads(guide.split("~~~json")[1].split("~~~")[0])
        plan["title"] = "</script><script>window.untrusted=1</script>"
        raw = io.TextIOWrapper(io.BytesIO(json.dumps(plan).encode()))
        with tempfile.TemporaryDirectory() as tmp, patch.object(debug.tempfile, "gettempdir", return_value=tmp), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.invoke(["--mode", "source", "--view-requested"], raw)
            path = Path(out.getvalue().strip())
            self.assertEqual(path.parent, Path(tmp).resolve())
            html = path.read_text(encoding="utf-8")
        payload = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>',
                                       html, re.DOTALL)[1])
        self.assertEqual([stop["index"] for stop in payload["guide"]], [0, 1])
        self.assertNotIn(plan["title"], html)
        self.assertIn("connect-src 'none'", html)
        js = re.search(r"<script>(.*?)</script>", html, re.DOTALL)[1]
        digest = base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
        self.assertIn("sha256-" + digest, html)

    def test_guide_anchors_can_focus_the_same_event_twice(self):
        stop = {"case": "write", "point": "before", "paths": ["dst"],
                "look": "Inspect dst.", "question": "What is stored?", "explain": "Check the byte."}
        guide = [dict(stop, side="base", focus=12), dict(stop, focus=13)]
        inspection.validate_guide({"guide": guide}, "record")
        run = inspection.decode(record(trace(bytes=[65])), ["write"], SITES)
        bound = inspection.bind_guide(guide, {"base": run, "head": run})
        self.assertEqual([x["index"] for x in bound], [0, 0])
        self.assertEqual(bound[1]["focus"], 13)
        self.assertEqual(run["traces"]["write"][0]["frames"][0]["line"], 12)
        for invalid in [dict(stop, focus=14), dict(stop, point="unknown"), dict(stop, case="other")]:
            with self.assertRaises(ValueError):
                inspection.bind_guide([invalid], {"base": run})
        for invalid in [dict(stop, side="other"), dict(stop, paths=["a"]*5), dict(stop, action="next")]:
            with self.assertRaises(ValueError):
                inspection.validate_guide({"guide": [invalid]}, "record")

    def test_guide_does_not_pair_misaligned_or_ambiguous_evidence(self):
        stop = dict(case="write", point="before")
        run = inspection.decode(record(trace()), ["write"], SITES)
        shifted = inspection.decode(record(trace()), ["write"], SITES)
        event = shifted["traces"]["write"][0]
        shifted["traces"]["write"].insert(0, dict(event, point="setup"))
        with self.assertRaises(ValueError):
            inspection.bind_guide([stop], {"base": run, "head": shifted})
        bound = inspection.bind_guide([dict(stop, side="head")], {"base": run, "head": shifted})
        self.assertEqual(bound[0]["index"], 1)
        shifted["traces"]["write"].append(event)
        with self.assertRaises(ValueError):
            inspection.bind_guide([stop], {"head": shifted})

    def test_live_guidance_cannot_issue_commands_or_choose_a_fake_position(self):
        stop = dict(site=0, line=12, paths=["value"], question="Which value?",
                    look="Read the argument.", explain="Compare with the caller.")
        inspection.validate(dict(PLAN, guide=[stop]), "live")
        for guide in [[stop, stop], [dict(stop, line=15)], [dict(stop, action="continue")],
                      [dict(stop, focus=13)], [dict(stop, index=0)], [dict(stop, point="before")]]:
            with self.assertRaises(ValueError):
                inspection.validate(dict(PLAN, guide=guide), "live")

    def test_fail_closed_on_malformed_program_and_ranges(self):
        self.assertEqual(inspection.validate(PLAN, "live"), b"example")
        for change in (dict(probe=""), dict(launch=[]), dict(probe="a"*16385),
                       dict(sites=[dict(file="../foo", first=1, count=1)]),
                       dict(breakpoints=[dict(site=0, line=99)]), dict(traces={}),
                       dict(views=[dict(kind="script", title="hi", paths=["a"])])):
            with self.assertRaises(ValueError):
                inspection.validate(PLAN | change, "live")

    def test_literal_format_is_only_for_preformatted_text(self):
        var = dict(name="args", value="(None,)", format="literal")
        inspection.validate_vars([var])
        for invalid in [dict(var, value=""), dict(var, value=42), dict(var, format="html")]:
            with self.assertRaises(ValueError):
                inspection.validate_vars([invalid])

    def test_trace_validation_and_complete_guest_output(self):
        good = trace(children=[dict(name="value", value=42)], bytes=[65, 0])
        self.assertEqual(inspection.decode(record(good), ["write"], SITES)["traces"], good)
        invalid = [record(trace(bytes=[True])), record(trace(bytes=[256])), record(dict()),
                   record(trace(bytes=[0]*257)), record(good).replace(b"DONE", b"FAILED"),
                   record(good).replace(b'"line": 12', b'"line": 10'), record(good)[:-5],
                   record(good) + b"extra", record(trace(children=[{}])),
                   START + b'{"write":[],"write":[]}\nDONE\n']
        for raw in invalid:
            with self.assertRaises((ValueError, KeyError)):
                inspection.decode(raw, ["write"], SITES)

    def test_two_snapshots_same_probe_and_stale_tips(self):
        args = debug.compare.arguments(ARGS, debugger=True)
        from types import SimpleNamespace
        vm = SimpleNamespace(prepare=lambda *_: None, images=debug.backend.RUNTIMES["x86_64"])
        calls = []

        def download(url, limit):
            calls.append(url)
            if "/pulls/" in url:
                return json.dumps(dict(base=dict(sha=args.base), head=dict(sha=args.head)))
            if "/compare/" in url:
                return json.dumps(dict(base_commit=dict(sha=args.base), merge_base_commit=dict(sha="c"*40)))
            return url.encode()
        vm.download = download
        with patch.object(debug, "record", return_value={}) as run:
            data = debug.execute(args, PLAN, b"probe", None, vm)
        self.assertEqual(len(calls), 5)
        self.assertEqual(calls[0], calls[-1])
        self.assertEqual(data["revisions"], dict(base="c"*40, head=args.head))
        self.assertEqual([x.args[3] for x in run.call_args_list], [b"probe"]*2)
        self.assertEqual([x.args[5] for x in run.call_args_list], ["c"*40, args.head])
        with patch.object(debug.compare, "check_tips", side_effect=[None, ValueError]), \
                patch.object(debug, "record", return_value={}), self.assertRaises(ValueError):
            debug.execute(args, PLAN, b"probe", None, vm)


class AdapterTests(unittest.TestCase):
    def test_deferred_launch_expand_and_read_memory(self):
        stream = (START + reply(1, "initialize", supportsConfigurationDoneRequest=True,
                               supportsReadMemoryRequest=True) + event("initialized") +
                  reply(3, "setBreakpoints", breakpoints=[{"verified": True}]) +
                  reply(4, "configurationDone") + reply(2, "launch") +
                  event("stopped", threadId=1, reason="entry") +
                  reply(5, "stackTrace", stackFrames=[dict(name="work", line=12, id=0,
                                                           source=dict(path="/tmp/source/lib.x"))]) +
                  reply(6, "scopes", scopes=[dict(variablesReference=3)]) +
                  reply(7, "variables", variables=[dict(name="item", value="object", variablesReference=4,
                                                         memoryReference="opaque")]) +
                  reply(8, "variables", variables=[dict(name="n", value="0")]) +
                  reply(9, "readMemory", address="0x1", data="QQA="))
        sink = io.BytesIO()
        client = dap.Client(io.BytesIO(stream), sink)
        state = client.launch(PLAN)
        var = state["frames"][0]["vars"][0]
        self.assertNotIn("opaque", json.dumps(state))
        result = client.action(dict(version=1, action="expand", key=var["ref"]))
        self.assertEqual(result["vars"][0]["name"], "n")
        result = client.action(dict(version=1, action="memory", key=var["memory"], count=2))
        self.assertEqual(result["bytes"], [65, 0])
        for update in (dict(count=257), dict(key=var["ref"]), dict(version=0), dict(action="evaluate")):
            with self.assertRaises(ValueError):
                client.action(dict(version=1, action="memory", key=var["memory"], count=2) | update)

    def test_rejected_line_restores_breakpoints_without_resuming(self):
        stream = (reply(1, "setBreakpoints", breakpoints=[dict(verified=False)]) +
                  reply(2, "setBreakpoints", breakpoints=[dict(verified=True, line=12)]))
        sink = io.BytesIO()
        client = dap.Client(io.BytesIO(stream), sink)
        client.points = PLAN["breakpoints"]
        client.sites = SITES
        client.paths = ["/tmp/source/lib.x"]
        result = client.action(dict(version=0, action="continue", breakpoints=[dict(site=0, line=13)]))
        self.assertEqual(result, dict(rejected=True, breakpoints=PLAN["breakpoints"]))
        self.assertNotIn(b'"continue"', sink.getvalue())

    def test_no_memory_handle_without_adapter_capability(self):
        stream = reply(1, "variables", variables=[dict(name="v", value="1", memoryReference="opaque")])
        client = dap.Client(io.BytesIO(stream), io.BytesIO())
        self.assertEqual(client.children(2), [dict(name="v", value="1")])

    def test_fail_closed_on_invalid_wire_messages(self):
        for payload in [b"Content-Length: 300000\r\n\r\n", b"noise",
                        message(type="request", command="runInTerminal"),
                        reply(1, "launch"), b"Content-Length: 5\r\n\r\n{}"]:
            with self.assertRaises(ValueError):
                dap.Client(io.BytesIO(payload), io.BytesIO()).receive()


if __name__ == "__main__":
    unittest.main()
