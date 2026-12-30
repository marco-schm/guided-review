"""Small, data-only contract shared by recorded, simulated and live views."""
import base64
import hashlib
import json
import tempfile
from pathlib import Path

import compare

HERE = Path(__file__).resolve().parent
LIMIT = 128 << 10


def require(condition):
    if not condition:
        raise ValueError("Invalid debugger data")


def loads(raw):
    return json.loads(raw, object_pairs_hook=compare.unique_object,
                      parse_constant=lambda _: require(False))


def text(value, maximum=256):
    require(isinstance(value, str) and 0 < len(value) <= maximum and "\0" not in value)
    value.encode("utf-8")
    return value


def sequence(items, limit, minimum=1):
    require(isinstance(items, list) and minimum <= len(items) <= limit)
    return items


def fields(obj, allowed):
    require(isinstance(obj, dict) and obj.keys() <= set(allowed.split()))


def number(n, maximum=10_000_000):
    require(type(n) is int and 1 <= n <= maximum)
    return n


def validate_guide(plan, mode):
    if "guide" not in plan:
        return
    anchors = set()
    for stop in sequence(plan["guide"], 24):
        keys = "site line" if mode == "live" else "case point focus"
        fields(stop, "look question paths hint explain highlight " + keys + (" side" if mode == "record" else ""))
        text(stop["look"], 240)
        text(stop["question"], 240)
        text(stop["explain"], 600)
        if "highlight" in stop:
            text(stop["highlight"], 120)
        if "hint" in stop:
            text(stop["hint"], 300)
        for path in sequence(stop["paths"], 4, 0):
            text(path)
        if mode == "live":
            location(stop, plan["sites"])
            anchor = (stop["site"], stop["line"])
            require(anchor not in anchors)
            anchors.add(anchor)
        else:
            text(stop["case"], 80)
            text(stop["point"], 100)
            if "focus" in stop:
                number(stop["focus"])
            if "side" in stop:
                require(stop["side"] in ("base", "head"))


def bind_guide(guide, runs):
    """Match coach notes to actual events, never to an assumed step count."""
    lessons = []
    for stop in guide:
        positions = set()
        for side, run in runs.items():
            if stop.get("side", side) != side:
                continue
            steps = run["traces"].get(stop["case"], [])
            matches = [i for i, step in enumerate(steps) if step["point"] == stop["point"]]
            require(len(matches) == 1)
            positions.add(matches[0])
            frame = steps[matches[0]]["frames"][0]
            if "focus" in stop:
                location(dict(site=frame["site"], line=stop["focus"]), run["sites"])
        require(len(positions) == 1)
        lessons.append(dict(stop, index=positions.pop()))
    return lessons


def validate(plan, mode):
    extra = {"source": "revision traces", "live": "probe launch adapter breakpoints",
             "record": "probe"}[mode]
    fields(plan, "title sites views hint guide " + extra)
    text(plan["title"], 160)
    if "hint" in plan:
        text(plan["hint"], 600)
    for view in sequence(plan.get("views", []), 6, 0):
        require(isinstance(view, dict))
        fields(view, "kind title paths cursor limit" if view.get("kind") == "bytes" else "kind title paths")
        for marker in ("cursor", "limit"):
            if marker in view:
                text(view[marker])
        text(view["title"], 80)
        require(view["kind"] in ("watch", "bytes", "table"))
        for path in sequence(view["paths"], 12):
            text(path)
    for site in sequence(plan["sites"], 8):
        fields(site, "file first " + ("lines" if mode == "source" else "count"))
        path = text(site["file"])
        require("\\" not in path and all(p not in ("", ".", "..") for p in path.split("/")))
        number(site["first"])
        if mode == "source":
            for line in sequence(site["lines"], 160):
                require(isinstance(line, str) and len(line) <= 1024)
        else:
            number(site["count"], 160)
    validate_guide(plan, mode)
    if mode == "source":
        text(plan["revision"])
        traces = plan["traces"]
        require(isinstance(traces, dict) and 1 <= len(traces) <= 16)
        validate_traces(traces, list(traces), plan["sites"])
        return
    probe = text(plan["probe"], compare.PROBE_LIMIT).encode()
    require(probe.strip() and len(probe) <= compare.PROBE_LIMIT)
    if mode == "live":
        text(plan["adapter"], 80)
        require(isinstance(plan["launch"], dict) and len(json.dumps(plan["launch"])) <= 8192)
        for bp in sequence(plan["breakpoints"], 24):
            fields(bp, "site line")
            location(bp, plan["sites"])
    return probe


def location(loc, sites):
    require(type(loc["site"]) is int and 0 <= loc["site"] < len(sites))
    site = sites[loc["site"]]
    size = len(site["lines"]) if "lines" in site else site["count"]
    require(0 <= number(loc["line"]) - site["first"] < size)


def validate_vars(items, depth=0):
    require(depth <= 6)
    for v in sequence(items, 80, 0):
        fields(v, "name value type children bytes address format")
        text(v["name"], 128)
        require(compare.scalar(v["value"]))
        if "format" in v:
            require(v["format"] == "literal" and isinstance(v["value"], str) and v["value"])
        for key in ("type", "address"):
            if key in v:
                text(v[key], 128)
        if "bytes" in v:
            require(all(type(b) is int and 0 <= b <= 255 for b in sequence(v["bytes"], 256)))
        if "children" in v:
            validate_vars(v["children"], depth + 1)


def validate_traces(traces, cases, sites):
    require(isinstance(traces, dict) and set(traces) == set(cases))
    for case, steps in traces.items():
        text(case, 80)
        for step in sequence(steps, 128):
            fields(step, "point frames")
            text(step["point"], 100)
            for frame in sequence(step["frames"], 24):
                fields(frame, "name site line vars")
                text(frame["name"], 160)
                location(frame, sites)
                validate_vars(frame["vars"])


def excerpts(raw, sites):
    rows = loads(raw)
    sequence(rows, len(sites), len(sites))
    result = []
    for site, lines in zip(sites, rows):
        for line in sequence(lines, site["count"]):
            require(isinstance(line, str) and len(line) <= 1024)
        result.append(dict(site, lines=lines))
    return result


def decode(raw, cases, sites):
    parts = raw.splitlines()
    require(len(raw) <= LIMIT and len(parts) == 4 and
            parts[0] == b"READY 3.12.16 7.3.9-0-virt" and parts[3] == b"DONE")
    actual = excerpts(parts[1], sites)
    traces = loads(parts[2])
    validate_traces(traces, cases, actual)
    return dict(sites=actual, traces=traces)


def page(data):
    template = (HERE / "inspector.html").read_text(encoding="utf-8")
    script = (HERE / "inspector.js").read_text(encoding="utf-8")
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    payload = json.dumps(data, allow_nan=False, ensure_ascii=True).replace("<", "\\u003c")
    return (template.replace("SCRIPT_HASH", digest)
            .replace("CONNECT", "'self'" if data["mode"] == "live" else "'none'")
            .replace("SCRIPT_BODY", script).replace("SESSION_JSON", payload)).encode()


def save(data, root):
    with tempfile.NamedTemporaryFile(dir=root, suffix=".html", prefix="review-", delete=False) as f:
        f.write(page(data))
        return f.name
