"""Small synchronous DAP client. Only the guest owns a debugger or a debuggee."""
import base64
import json
import re

from inspection import excerpts, fields, loads, location, number, require, sequence, text


class UnverifiedBreakpoint(ValueError):
    """The adapter could not bind an exact source position."""


class Client:
    def __init__(self, reader, writer):
        self.reader, self.writer = reader, writer
        self.seq = 0
        self.responses = {}
        self.ready = self.finished = False
        self.stopped = None
        self.remaining = 8 << 20
        self.version = 0
        self.handles = {}
        self.points = []
        self.capabilities = {}

    def send(self, command, **arguments):
        self.seq += 1
        data = json.dumps(dict(type="request", seq=self.seq, command=command,
                               arguments=arguments), allow_nan=False).encode()
        require(len(data) <= 16384)
        self.writer.write(b"Content-Length: %d\r\n\r\n" % len(data) + data)
        self.writer.flush()
        return self.seq

    def receive(self):
        header = self.reader.readline(80)
        match = re.fullmatch(rb"(?i:Content-Length): *([0-9]{1,6})\r\n", header)
        require(match and self.reader.readline(4) == b"\r\n")
        length = number(int(match[1]), 256 << 10)
        self.remaining -= length + len(header) + 2
        require(self.remaining >= 0)
        data = self.reader.read(length)
        require(len(data) == length)
        msg = loads(data)
        # No reverse requests (including runInTerminal), unsolicited replies or host I/O.
        if msg["type"] == "response":
            key = number(msg["request_seq"])
            require(key <= self.seq and key not in self.responses and len(self.responses) < 8)
            self.responses[key] = msg
            return
        require(msg["type"] == "event")
        event = msg["event"]
        if event == "initialized":
            self.ready = True
        elif event == "stopped":
            self.stopped = msg["body"]
        elif event in ("terminated", "exited"):
            self.finished = True

    def reply(self, seq, name):
        while seq not in self.responses:
            self.receive()
        msg = self.responses.pop(seq)
        require(msg["command"] == name and msg["success"] is True)
        body = msg.get("body", {})
        require(isinstance(body, dict))
        return body

    def call(self, cmd, **args):
        return self.reply(self.send(cmd, **args), cmd)

    def launch(self, plan):
        require(self.reader.readline(128).strip() == b"READY 3.12.16 7.3.9-0-virt")
        self.sites = excerpts(self.reader.readline(65538), plan["sites"])
        self.paths = ["/tmp/source/" + site["file"] for site in self.sites]
        self.capabilities = self.call("initialize", adapterID=plan["adapter"],
                                      clientID="guided-review", linesStartAt1=True,
                                      columnsStartAt1=True, pathFormat="path",
                                      supportsRunInTerminalRequest=False,
                                      supportsVariableType=True, supportsMemoryReferences=True)
        request = self.send("launch", **plan["launch"])
        while not self.ready:
            if request in self.responses and not self.responses[request].get("success"):
                raise ValueError("Adapter launch failed")
            self.receive()
        self.breakpoints(plan["breakpoints"])
        if self.capabilities.get("supportsConfigurationDoneRequest") is True:
            self.call("configurationDone")
        self.reply(request, "launch")
        return self.pause()

    def breakpoints(self, points):
        grouped = {path: [] for path in self.paths}
        for bp in sequence(points, 24, 0):
            fields(bp, "site line")
            location(bp, self.sites)
            grouped[self.paths[bp["site"]]].append({"line": bp["line"]})
        for path, entries in grouped.items():
            body = self.call("setBreakpoints", source={"path": path}, breakpoints=entries)
            results = sequence(body["breakpoints"], len(entries), len(entries))
            for expected, result in zip(entries, results):
                if (result.get("verified") is not True or
                        result.get("line", expected["line"]) != expected["line"]):
                    raise UnverifiedBreakpoint("Choose a verified executable line")
        self.points = points

    def pause(self):
        self.version += 1
        self.handles.clear()
        while not self.finished and self.stopped is None:
            self.receive()
        if self.finished:
            return dict(finished=True)
        self.thread = self.stopped.get("threadId")
        if self.thread is None:
            self.thread = self.call("threads")["threads"][0]["id"]
        number(self.thread, 2**53 - 1)
        raw = self.call("stackTrace", threadId=self.thread, startFrame=0, levels=24)
        frames = []
        self.ids = []
        for frame in sequence(raw["stackFrames"], 1024)[:24]:
            path = frame.get("source", {}).get("path")
            line = frame["line"]
            site = next((i for i, p in enumerate(self.paths) if p == path and
                         0 <= line - self.sites[i]["first"] < len(self.sites[i]["lines"])), None)
            self.ids.append(frame["id"])
            frames.append(dict(name=text(frame["name"]), site=site, line=line, vars=[]))
        frames[0]["vars"] = self.variables(0)
        return dict(frames=frames, point=text(self.stopped["reason"]), thread=self.thread,
                    version=self.version)

    def handle(self, kind, value):
        require(len(self.handles) < 4096)
        key = len(self.handles) + 1
        self.handles[key] = (kind, value)
        return key

    def resolve(self, key, kind):
        actual, value = self.handles[number(key)]
        require(actual == kind)
        return value

    def variables(self, index):
        require(type(index) is int and 0 <= index < len(self.ids))
        scopes = self.call("scopes", frameId=self.ids[index])["scopes"]
        result = []
        for scope in sequence(scopes, 32, 0):
            ref = scope["variablesReference"]
            if not ref:
                continue
            if scope.get("expensive") or scope.get("presentationHint") in ("globals", "registers"):
                result.append(dict(name=text(scope["name"]), value="…", ref=self.handle("vars", ref)))
            else:
                result.extend(self.children(ref))
            if len(result) > 160:
                raise ValueError("Narrow the selected scopes")
        return result

    def children(self, ref):
        result = []
        body = self.call("variables", variablesReference=number(ref, 2**53 - 1))
        for item in sequence(body["variables"], 4096, 0)[:128]:
            require(isinstance(item["value"], str))
            row = dict(name=text(item["name"]), value=item["value"][:1024])
            if item.get("type"):
                row["type"] = text(item["type"])
            if item.get("variablesReference"):
                row["ref"] = self.handle("vars", item["variablesReference"])
            if item.get("memoryReference") and self.capabilities.get("supportsReadMemoryRequest") is True:
                row["memory"] = self.handle("memory", text(item["memoryReference"]))
            result.append(row)
        if len(body["variables"]) > 128:
            result.append(dict(name="…", value="Only the first 128 entries shown"))
        return result

    def action(self, request):
        require(not self.finished and request["version"] == self.version)
        cmd = request["action"]
        if cmd == "frame":
            return dict(vars=self.variables(request["index"]))
        if cmd == "expand":
            return dict(vars=self.children(self.resolve(request["key"], "vars")))
        if cmd == "memory":
            ref = self.resolve(request["key"], "memory")
            data = self.call("readMemory", memoryReference=ref, count=number(request["count"], 256))
            raw = base64.b64decode(data["data"], validate=True)
            require(0 < len(raw) <= request["count"])
            return dict(address=text(data["address"]), bytes=list(raw))
        require(cmd in ("next", "stepIn", "stepOut", "continue"))
        # Leave the process paused if the user picks a non-executable line.
        if request["breakpoints"] != self.points:
            try:
                self.breakpoints(request["breakpoints"])
            except UnverifiedBreakpoint:
                self.breakpoints(self.points)
                return dict(rejected=True, breakpoints=self.points)
        self.stopped = None
        self.call(cmd, threadId=self.thread)
        return self.pause()
