"""Loopback endpoints for the native host runs (ticket D). Standard library only.

ScriptedModel stands where a host expects its model provider. It holds no
model and reasons about nothing: it reads the prompt the host built, takes the
installed plugin root out of the command or skill text the host expanded, and
asks the host's own shell tool to run a fixed list of packaged commands. A host
that did not discover, load and expand the installed plugin gives it no root,
and the run stops as blocked.

EgressTrap is the only proxy the host knows. It connects to nothing, answers
every request 403 and records the target, so an attempted egress is evidence.
"""
from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BEGIN, END = "__ONKC_BEGIN__", "__ONKC_END__"
SHELL_TOOLS = {"Bash": "command", "run_terminal_command": "command", "Shell": "command",
               "exec_command": "cmd"}


def activation(host: str, command: str, prompt: str) -> str | None:
    """The installed plugin root, read from the text the host expanded for this command."""
    if host == "codex":  # Codex loads the packaged skill; it has no plugin commands
        m = re.search(r"<skill>\s*<name>ontology-knowledge-capture:onkc</name>\s*<path>([^<]+)/skills/onkc/SKILL\.md</path>",
                      prompt)
        return m.group(1) if m else None
    head = {"claude-code": rf"<command-name>/ontology-knowledge-capture:{command}</command-name>",
            # Grok 1 names the command in a skill tag; Grok 2 attaches it as a named skill.
            "grok-build": rf'<skill name="{command}" args=|<manually_attached_skills>[\s\S]*?\nSkill Name: {command}\n'}[host]
    if not re.search(head, prompt):
        return None
    m = re.search(r"call `([^`]+)/scripts/onkc`", prompt)
    return m.group(1) if m else None


def _texts(x) -> str:
    if isinstance(x, str):
        return x
    if isinstance(x, list):
        return "\n".join(_texts(i) for i in x)
    if isinstance(x, dict):
        return "\n".join(_texts(x[k]) for k in ("text", "content", "output") if k in x)
    return ""


def _plain(text: str) -> str:
    """Grok 2 sends a tool result as one JSON string literal."""
    try:
        v = json.loads(text)
    except ValueError:
        return text
    return v if isinstance(v, str) else text


def parse_request(path: str, body: dict) -> dict:
    """Protocol, shell tool, prompt text and the tool results sent so far."""
    if path.endswith("/messages"):
        proto, items = "messages", body.get("messages", [])
        results = {b["tool_use_id"]: _texts(b.get("content")) for m in items if isinstance(m.get("content"), list)
                   for b in m["content"] if b.get("type") == "tool_result"}
    elif path.endswith("/responses"):
        proto, items = "responses", body.get("input", [])
        results = {i["call_id"]: _texts(i.get("output")) for i in items if i.get("type") == "function_call_output"}
    else:
        proto, items = "chat", body.get("messages", [])
        results = {m["tool_call_id"]: _plain(_texts(m.get("content"))) for m in items
                   if m.get("role") == "tool"}
    prompt = "\n".join(_texts(i.get("content")) for i in items if i.get("role") == "user")
    names = [(t.get("function") or t).get("name") for t in body.get("tools") or []]
    return {"proto": proto, "tool": next((n for n in names if n in SHELL_TOOLS), None), "prompt": prompt,
            "results": results}


def _sse(events) -> bytes:
    out = []
    for name, data in events:
        out.append((f"event: {name}\n" if name else "") + "data: " + (data if isinstance(data, str) else json.dumps(data)) + "\n\n")
    return "".join(out).encode()


def reply(proto: str, n: int, text: str | None = None, tool: str | None = None, args: dict | None = None) -> bytes:
    """One streamed assistant turn: either plain text or one shell tool call."""
    call, js = f"call_{n}", json.dumps(args or {})
    if proto == "messages":
        block = {"type": "tool_use", "id": call, "name": tool, "input": {}} if tool else {"type": "text", "text": ""}
        delta = {"type": "input_json_delta", "partial_json": js} if tool else {"type": "text_delta", "text": text}
        return _sse([
            ("message_start", {"type": "message_start", "message": {
                "id": f"msg_{n}", "type": "message", "role": "assistant", "model": "onkc-loopback", "content": [],
                "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}}),
            ("content_block_start", {"type": "content_block_start", "index": 0, "content_block": block}),
            ("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": delta}),
            ("content_block_stop", {"type": "content_block_stop", "index": 0}),
            ("message_delta", {"type": "message_delta", "delta": {"stop_reason": "tool_use" if tool else "end_turn",
                                                                  "stop_sequence": None}, "usage": {"output_tokens": 1}}),
            ("message_stop", {"type": "message_stop"})])
    if proto == "responses":
        item = ({"type": "function_call", "id": f"fc_{n}", "call_id": call, "name": tool, "arguments": js} if tool else
                {"type": "message", "id": f"m_{n}", "role": "assistant", "content": [{"type": "output_text", "text": text}]})
        return _sse([
            ("response.created", {"type": "response.created", "response": {"id": f"r_{n}"}}),
            ("response.output_item.done", {"type": "response.output_item.done", "output_index": 0, "item": item}),
            ("response.completed", {"type": "response.completed", "response": {
                "id": f"r_{n}", "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}}})])
    base = {"id": f"c_{n}", "object": "chat.completion.chunk", "created": 0, "model": "onkc-loopback"}
    d = ({"role": "assistant", "tool_calls": [{"index": 0, "id": call, "type": "function",
                                               "function": {"name": tool, "arguments": js}}]} if tool else
         {"role": "assistant", "content": text})
    return _sse([
        (None, {**base, "choices": [{"index": 0, "delta": d, "finish_reason": None}]}),
        (None, {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls" if tool else "stop"}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}),
        (None, "[DONE]")])


def unwrap(text: str) -> tuple[str, int] | None:
    """Stdout and exit code of one wrapped command, out of the host's tool result."""
    m = re.search(rf"{BEGIN}\r?\n(.*?){END} (\d+)", text, re.S)
    return (m.group(1).strip(), int(m.group(2))) if m else None


class _Server:
    def __init__(self, handler):
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class ScriptedModel(_Server):
    """`steps` is a list of (step id, shell command with {ROOT})."""

    def __init__(self, host: str, command: str, steps: list, prelude: str = ""):
        self.host, self.command, self.steps, self.prelude = host, command, steps, prelude
        self.root: str | None = None
        self.results: dict = {}
        self.error: str | None = None
        self.tool: str | None = None
        self.n = 0
        self.lock = threading.Lock()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, body, ctype):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_HEAD(self):
                self._send(200, b"", "text/plain")

            def do_GET(self):
                self._send(404, b"{}", "application/json")

            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("content-length") or 0))
                path = self.path.split("?")[0]
                if path.endswith("/count_tokens"):
                    return self._send(200, b'{"input_tokens": 1}', "application/json")
                try:
                    body = json.loads(raw)
                except ValueError:
                    return self._send(400, b"{}", "application/json")
                if not path.endswith(("/messages", "/responses", "/chat/completions")):
                    return self._send(404, b"{}", "application/json")
                self._send(200, outer.turn(path, body), "text/event-stream")

        super().__init__(Handler)

    def turn(self, path: str, body: dict) -> bytes:
        with self.lock:
            self.n += 1
            r = parse_request(path, body)
            if r["tool"] is None:  # a side request such as a session title
                return reply(r["proto"], self.n, text="onkc conformance")
            if self.root is None:
                self.root = activation(self.host, self.command, r["prompt"])
                if self.root is None:
                    self.error = f"the host prompt carries no expanded {self.command} from the installed plugin"
                    return reply(r["proto"], self.n, text="blocked: plugin not activated")
            self.tool = r["tool"]
            for i, (sid, _) in enumerate(self.steps):
                text = r["results"].get(f"call_{1000 + i}")
                if text is None:
                    cmd = self.steps[i][1].replace("{ROOT}", self.root)
                    args = {SHELL_TOOLS[r["tool"]]: f"{self.prelude}echo {BEGIN}; {cmd}; echo \"{END} $?\"",
                            "description": f"ONKC conformance step {sid}"}
                    if r["tool"] == "exec_command":
                        args.pop("description")
                        args["yield_time_ms"] = 30000
                    return reply(r["proto"], 1000 + i, tool=r["tool"], args=args)
                self.results.setdefault(sid, text)
            return reply(r["proto"], self.n, text="done")


class EgressTrap(_Server):
    def __init__(self):
        self.attempts: list[str] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _deny(self):
                outer.attempts.append(f"{self.command} {self.path}")
                self.send_response(403)
                self.send_header("Content-Length", "0")
                self.end_headers()

            do_CONNECT = do_GET = do_POST = do_HEAD = do_PUT = _deny

        super().__init__(Handler)
