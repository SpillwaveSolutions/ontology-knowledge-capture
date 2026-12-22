"""What each host would send to a model, checked at no cost: preflight.py --out DIR [--arm ARM]

Runs the same command line, sandbox and environment as run.py against a loopback endpoint that records the first
request and answers "done". Fails if a host does not offer the onkc skill, offers a tool that reaches outside services,
or carries the operator's planning-board instructions. A dummy key is used, so no sign-in is sent anywhere.
"""
from __future__ import annotations

import argparse
import json
import re
import secrets
import shutil
import subprocess
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run as R  # noqa: E402
import tasks as T  # noqa: E402

sys.path.insert(0, str(T.ROOT))
from conformance.loopback import _Server, reply  # noqa: E402

KEY = "offline-loopback-not-a-credential"
OUTSIDE = re.compile(r"mcp|github|notion|slack|gmail|imessage|web_?search|web_?fetch|x_search", re.I)


class Recorder(_Server):
    def __init__(self):
        self.bodies: list = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"{}")
                path = self.path.split("?")[0]
                if path.endswith("/count_tokens"):
                    data, kind = b'{"input_tokens": 1}', "application/json"
                else:
                    outer.bodies.append(body)
                    proto = "messages" if path.endswith("/messages") else "responses" if path.endswith("/responses") else "chat"
                    data, kind = reply(proto, len(outer.bodies), text="done"), "text/event-stream"
                self.send_response(200)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        super().__init__(H)


def look(arm: str, out: Path, pkg: Path) -> dict:
    host = R.HOSTS[arm][0]
    live = R.LIVE / "live" / secrets.token_hex(6)
    ws = live / "ws"
    ws.mkdir(parents=True)
    (live / "tmp").mkdir()
    T.seed("approved", ws, pkg, live)
    R.link_skill(host, ws, pkg)
    rec = Recorder()
    env, cmd = R.base_env(live), R.argv(arm, T.TASKS["advising"]["prompt"], live, pkg)
    url = f"http://127.0.0.1:{rec.port}"
    if host == "claude-code":
        env |= {"ANTHROPIC_BASE_URL": url, "ANTHROPIC_API_KEY": KEY}
    elif host == "codex":
        cmd[-1:-1] = ["-c", 'model_provider="loop"', "-c", 'model_providers.loop.name="loop"', "-c",
                      f'model_providers.loop.base_url="{url}/v1"', "-c", 'model_providers.loop.wire_api="responses"']
    else:
        cfg = live / "loop.toml"
        cfg.write_text(f'[models]\ndefault = "loop"\n[model.loop]\nmodel = "loop"\nbase_url = "{url}/v1"\n'
                       f'api_backend = "chat_completions"\napi_key = "{KEY}"\ncontext_window = 200000\n')
        env["GROK_CONFIG"] = str(cfg)
        cmd[cmd.index("-m") + 1] = "loop"
    try:
        p = subprocess.run(cmd, cwd=ws, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
        note = (p.stderr or p.stdout)[-600:]
    except subprocess.TimeoutExpired:
        note = "timeout"
    rec.close()
    shutil.rmtree(live, ignore_errors=True)
    main = next((b for b in rec.bodies if b.get("tools")), None)
    if main is None:
        return {"arm": arm, "ok": False, "why": ["no model request with tools"], "note": note}
    text = json.dumps(main)
    (out / f"preflight-{arm}.json").write_text(json.dumps(main, indent=1))
    names = [(t.get("function") or t).get("name") or t.get("type") for t in main["tools"]]
    why = [w for w, bad in {"onkc skill not offered": "Capture, review, resolve and export a pinned ontology" not in text,
                            "planning-board instructions present": re.search(r"planning.board", text, re.I) is not None}.items() if bad]
    why += [f"outside tool {n}" for n in names if n and OUTSIDE.search(n)]
    return {"arm": arm, "ok": not why, "why": why, "tools": names, "request_chars": len(text)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--arm", choices=list(R.HOSTS))
    a = ap.parse_args()
    out = a.out.resolve()
    R.check_versions()
    pkg, _ = R.prepare(out)
    res = [look(x, out, pkg) for x in ([a.arm] if a.arm else R.MAIN)]
    print(json.dumps(res, indent=1))
    sys.exit(0 if all(r["ok"] for r in res) else 1)
