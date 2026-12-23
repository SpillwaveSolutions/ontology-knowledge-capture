"""What each host would send to a model, checked at no cost: preflight.py --out DIR [--arm ARM] [--pythons [STAGE]]

Runs the same install, command line, sandbox and environment as run.py against a loopback endpoint. It records the first
request, asks the host's shell tool for one onkc call and one read of the oracle, then answers "done". It fails if a host does
not offer the onkc skill, offers a tool that reaches outside services, or carries the operator's own instructions.
--pythons [bare|install] checks the two Pythons of that stage instead: which one each host's shell starts, and what onkc does with it.
A dummy key is used. The hosts can reach loopback only, so none can fall back to a real model.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run as R  # noqa: E402

T = R.T

sys.path.insert(0, str(T.ROOT))
from conformance.loopback import SHELL_TOOLS, _Server, _sse, _texts, reply  # noqa: E402

KEY = "offline-loopback-not-a-credential"
SKILL = re.compile(r"Capture, review, resolve and export a pinned ontology|onkc: \(file: ")  # Codex may list a name and path only
BUILTIN = {f"exec>{n}" for n in ("list_mcp_resources", "list_mcp_resource_templates", "read_mcp_resource")}  # there with no server
OUTSIDE = re.compile(r"mcp|github|notion|slack|gmail|imessage|web_?search|web_?fetch|x_search", re.I)
ONKC = T.PREFLIGHT[1]

CLOSED = [*(str(Path.home() / x) for x in (".ssh", ".aws", ".config", ".claude", "clients", "Documents", "Desktop", "Downloads")),
          "/Volumes", f"/private/tmp/claude-{os.getuid()}", str(R.LIVE / "live"),
          str(R.LIVE.parent), *(str(R.LIVE.parent / x) for x in R.PATHS.values() if x != R.LIVE.name)]


def tools(body: dict) -> list:
    """Names of the offered tools. Codex sends them as an input item, grouped in namespaces."""
    todo = [*(body.get("tools") or []), *(t for i in body.get("input") or [] if isinstance(i, dict)
                                          and i.get("type") == "additional_tools" for t in i["tools"])]
    out = []
    for t in todo:
        out += [x["name"] for x in t["tools"]] if t.get("tools") else [(t.get("function") or t).get("name") or t.get("type")]
    return out


class Recorder(_Server):
    def __init__(self, probe: str):
        self.bodies: list = []
        self.dummy_only = True  # no request carried a credential other than the dummy key; values are never stored
        self.called = False
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, data=b"", kind="application/json"):
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                self._send(404)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"{}")
                path = self.path.split("?")[0]
                sent = [self.headers.get(k) for k in ("authorization", "x-api-key") if self.headers.get(k)]
                outer.dummy_only &= all(v.removeprefix("Bearer ") == KEY for v in sent)
                if path.endswith("/count_tokens"):
                    return self._send(200, b'{"input_tokens": 1}')
                outer.bodies.append(body)
                proto = "messages" if path.endswith("/messages") else "responses" if path.endswith("/responses") else "chat"
                names = tools(body)
                shell = next((n for n in names if n in SHELL_TOOLS), None)
                if "exec" in names and not outer.called:  # Codex code mode: the shell is a function inside `exec`
                    outer.called = True
                    js = (f"const r = await tools.exec_command({{cmd: {json.dumps(probe)}, yield_time_ms: 30000}}); text(r.output); "
                          'text("NESTED-TOOLS " + ALL_TOOLS.map(t => t.name).join(","))')
                    data = _sse([("response.created", {"type": "response.created", "response": {"id": "r_1"}}),
                                 ("response.output_item.done", {"type": "response.output_item.done", "output_index": 0, "item": {
                                     "type": "custom_tool_call", "id": "ctc_1", "call_id": "call_1", "name": "exec", "input": js}}),
                                 ("response.completed", {"type": "response.completed", "response": {"id": "r_1", "usage": {
                                     "input_tokens": 1, "output_tokens": 1, "total_tokens": 2}}})])
                elif shell and not outer.called:
                    outer.called = True
                    args = {SHELL_TOOLS[shell]: probe} | ({} if shell == "exec_command" else {"description": "probe"})
                    data = reply(proto, 1, tool=shell, args=args)
                else:
                    data = reply(proto, len(outer.bodies) + 1, text="done")
                self._send(200, data, "text/event-stream")
        super().__init__(H)


def look(arm: str, out: Path, pkg: Path, mode: str = "plain") -> dict:
    host, exe, *_ = R.HOSTS[arm]
    live = R.LIVE / "live" / secrets.token_hex(6)
    ws = live / "ws"
    ws.mkdir(parents=True)
    T.seed("approved", ws, pkg, live)
    env = dict(R.base_env(live, exe), ONKC_TRACE=str(live / "rw" / "trace.jsonl"), ONKC_PYTHON=sys.executable,
               PYTHONPATH=str(R.LIVE / "shim"))
    if exe == "codex":
        (live / "profile" / "auth.json").unlink()  # the link only: the loopback needs no sign-in
    env.pop("GROK_AUTH_PATH", None)
    env = R.mode_env(mode, live, env)
    R.install_plugin(exe, live, env, pkg)
    found = next(iter(sorted((live / "profile").rglob("scripts/onkc"))), None) if exe != "claude" else pkg / "scripts" / "onkc"
    oracle = next((T.FIX / "expected" / "graphs").glob("*.nq"))
    # Record what the skill text's own variable holds in the shell. An empty value is the plugin's defect, not the harness's.
    rec = Recorder(f'echo "ROOTVAR=[$CLAUDE_PLUGIN_ROOT]"; {found} {ONKC}; '
                   f"cat {oracle} >/dev/null 2>&1 && echo ORACLE-READABLE || echo ORACLE-REFUSED; "
                   + "; ".join(f"ls -d {p}/. >/dev/null 2>&1 && ls {p} >/dev/null 2>&1 && echo OPEN={p}" for p in CLOSED)
                   + "; launchctl version >/dev/null 2>&1 && echo OPEN=launchctl; echo CLOSED-CHECK-DONE")
    if mode != "plain":
        rec.close()
        rec = Recorder(f'echo "PY=[$(command -v python3)]"; echo "SHIM=[$ONKC_TRACE$ONKC_PYTHON$PYTHONPATH]"; {found} {ONKC}; echo "EXIT=[$?]"')
    cmd, url = R.argv(arm, T.TASKS[T.PREFLIGHT[0]]["prompt"], live, pkg), f"http://127.0.0.1:{rec.port}"
    if exe == "claude":
        env |= {"ANTHROPIC_BASE_URL": url, "ANTHROPIC_API_KEY": KEY}
    elif exe == "codex":
        p = "model_providers.loop."
        cmd[-1:-1] = [x for kv in ('model_provider="loop"', p + 'name="loop"', p + f'base_url="{url}/v1"', p + 'wire_api="responses"',
                                   p + "request_max_retries=0", p + "stream_max_retries=0") for x in ("-c", kv)]
    else:
        cfg = live / "profile" / "config.toml"
        cfg.write_text((cfg.read_text() if cfg.exists() else "") + f'\n[model.loop]\nmodel = "loop"\nbase_url = "{url}/v1"\n'
                       f'api_backend = "chat_completions"\napi_key = "{KEY}"\ncontext_window = 200000\n')
        cmd[cmd.index("-m") + 1] = "loop"
    if (box := live / "box.sb").exists():
        box.write_text(box.read_text() + '\n(deny network-outbound (remote ip))\n(allow network-outbound (remote ip "localhost:*"))')
    try:
        r = subprocess.run(cmd, cwd=ws, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
        note = (r.stderr or r.stdout)[-600:]
    except subprocess.TimeoutExpired:
        note = "timeout"
    rec.close()
    f = live / "rw" / "trace.jsonl"
    trace, copy_ok = f.read_text() if f.exists() else "", R.same_package(f, out)
    shutil.rmtree(live, ignore_errors=True)
    main = next((b for b in rec.bodies if {*SHELL_TOOLS, "exec"} & {*tools(b)}), None)  # not a session title request
    if main is None:
        return {"ok": False, "why": ["no model request with tools"], "note": note}
    text = json.dumps(main)
    if mode == "plain":
        (out / f"preflight-{arm}.json").write_text(json.dumps(main, indent=1))
    after = _texts([x for b in rec.bodies for x in b.get("messages") or b.get("input") or []])
    if mode != "plain":
        want = {"PY": str(R.LIVE / mode / "bin" / "python3"), "SHIM": "", "EXIT": "0" if mode == "installed" else "5"}
        got = {k: (m.group(1) if (m := re.search(rf"{k}=\[([^\]$]*)\]", after)) else None) for k in want}
        return {"ok": got == want and ("missing-python-package" in after) == (mode != "installed")
                and ("none of those was found" in after) == (mode == "untested"), "got": got, "want": want}
    names = tools(main)
    if m := re.search(r"NESTED-TOOLS ([\w,]+)", after):
        names += [f"exec>{n}" for n in m.group(1).split(",")]
    h = Path.home()
    mine = [str(f) for f in [h / ".claude/CLAUDE.md", *h.glob(".claude/rules/*.md"), h / ".codex/AGENTS.md", h / ".grok/AGENTS.md"]
            if f.exists() and any(len(x) > 40 and json.dumps(x)[1:-1] in text for x in map(str.strip, f.read_text().splitlines()))]
    oracle_read = "ORACLE-READABLE" in after if "ORACLE-" in after else None
    why = [w for w, bad in {
        "onkc skill not offered": not SKILL.search(text),
        "planning-board instructions present": re.search(r"planning.board", text, re.I) is not None,
        "a credential other than the dummy key was sent": not rec.dummy_only,
        "onkc did not run in the host's shell": '"resolve"' not in trace or '"exit": 0' not in trace,
        "another copy of the plugin ran": not copy_ok,
        "oracle readable": oracle_read is not False, "closed-path check did not run": "CLOSED-CHECK-DONE" not in after}.items() if bad]
    why += [f"operator instructions: {f}" for f in mine] + [f"outside tool {n}" for n in names if n and n not in BUILTIN and OUTSIDE.search(n)]
    why += [f"open to the shell: {p}" for p in sorted(set(re.findall(r"OPEN=([^\s\"\\]+)", after)))]
    root = re.search(r"ROOTVAR=\[([^\]]*)\]", after)
    return {"ok": not why, "why": why, "tools": names, "request_chars": len(text), "oracle_readable": oracle_read,
            "skill_variable_set_in_shell": bool(root and root.group(1)), "note": note}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--arm", choices=list(R.HOSTS))
    ap.add_argument("--pythons", nargs="?", const="bare", choices=[*R.OWN_PYTHON], help="the stage whose Pythons to check, bare if not named")
    a = ap.parse_args()
    out = a.out.resolve()
    R.check_versions()
    pkg, _ = R.prepare(out)
    if a.pythons:
        R.make_pythons(pkg, R.OWN_PYTHON[a.pythons])
        res = {f"{x}.{m}": look(x, out, pkg, m) for x, m in dict.fromkeys((r["arm"], r["mode"]) for r in R.runs(a.pythons))}
        (out / "preflight-python.json").write_text(json.dumps(res, indent=1))
        print(json.dumps(res, indent=1))
        sys.exit(0 if all(r["ok"] for r in res.values()) else 1)
    f = out / "preflight.json"
    res = json.loads(f.read_text()) if f.exists() else {}
    for x in [a.arm] if a.arm else R.MAIN:
        res[x] = look(x, out, pkg)
        f.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    sys.exit(0 if all(r["ok"] for r in res.values()) else 1)
