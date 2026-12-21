"""Run the real-model screen. See PLAN.md. Every model call uses the operator's existing sign-in.

    run.py plan                                   print the run list, call nothing
    run.py run --out DIR --stage smoke|main|probe run a stage (resumable: finished runs are kept)
    run.py score --out DIR                        mechanical checks again from the saved evidence

Codex and Grok must already list the plugin (PLAN.md, "Install"). Claude Code loads it with --plugin-dir.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "pack")]
import tasks as T  # noqa: E402

PLUGIN = "ontology-knowledge-capture"
HOSTS = {  # arm: (host, binary, model, effort)
    "claude-code": ("claude-code", "claude", "opus", None),
    "codex": ("codex", "codex", "gpt-6.3-astra", "high"),
    "grok-build": ("grok-build", "grok", "grok-4.7", "medium"),
    "grok-build-gemini": ("grok-build", "grok", "gemini-4-argon", "medium"),
}
MAIN = ["claude-code", "codex", "grok-build"]
REPEATS, TIMEOUT, SEED = 3, 360, 510


def runs(stage: str) -> list[dict]:
    if stage == "smoke":
        rs = [dict(arm=a, task=t, mode="explicit", rep=1) for t in T.EXPLICIT for a in MAIN]
    elif stage == "probe":
        rs = [dict(arm="grok-build-gemini", task=t, mode="plain", rep=1) for t in T.TASKS]
    else:
        rs = []
        for rep in range(1, REPEATS + 1):  # whole rounds, each in its own shuffled order
            block = [dict(arm=a, task=t, mode="plain", rep=rep) for a in MAIN for t in T.TASKS]
            random.Random(SEED + rep).shuffle(block)
            rs += block
    return [dict(r, id=f"{r['arm']}.{r['task']}.{r['mode']}.{r['rep']}") for r in rs]


def seatbelt(ws: Path) -> str:
    """Claude Code and Grok have no writable-folder limit for their shell here, so the OS sets one.
    Network stays open for the model. Codex uses its own workspace-write sandbox."""
    h, q = Path.home(), json.dumps
    ok = [ws, "/private/tmp", "/private/var/folders", "/dev", h / ".claude", h / ".grok", h / "Library" / "Caches",
          h / "Library" / "Keychains"]
    return "\n".join(["(version 1)", "(allow default)", f"(deny file-write* (subpath {q(str(h))}))",
                      *(f"(allow file-write* (subpath {q(str(p))}))" for p in ok),
                      f"(allow file-write* (regex #\"^{h}/\\.claude\\.json\"))",
                      f"(deny file-read* (subpath {q(str(T.ROOT / 'fixtures'))}))",
                      *(f"(deny file-read* (subpath {q(str(h / p))}))" for p in (".ssh", ".aws", ".config/gh"))])


def argv(arm: str, prompt: str, ws: Path, pkg: Path, side: Path) -> list[str]:
    host, exe, model, effort = HOSTS[arm]
    b = shutil.which(exe) or exe
    box = []
    if host != "codex" and sys.platform == "darwin":
        (side / "box.sb").write_text(seatbelt(ws))
        box = ["/usr/bin/sandbox-exec", "-f", str(side / "box.sb")]
    if host == "claude-code":
        return [*box, b, "-p", prompt, "--plugin-dir", str(pkg), "--model", model, "--output-format", "stream-json",
                "--verbose", "--no-session-persistence", "--strict-mcp-config", "--settings", '{"disableAllHooks": true}',
                "--allowedTools", "Bash,Read,Write,Edit,Glob,Grep,Skill", "--permission-mode", "dontAsk"]
    if host == "codex":
        return [b, "exec", "--json", "--ephemeral", "--skip-git-repo-check", "-s", "workspace-write", "-C", str(ws),
                "-m", model, "-c", f'model_reasoning_effort="{effort}"', "-o", str(side / "final.txt"), prompt]
    return [*box, b, "-p", prompt, "-m", model, "--reasoning-effort", effort, "--output-format", "streaming-json",
            "--always-approve", "--no-memory", "--disable-web-search", "--no-auto-update", "--max-turns", "30"]


def prompt_for(r: dict) -> str:
    p = T.TASKS[r["task"]]["prompt"]
    if r["mode"] == "plain":
        return p
    c, host = T.EXPLICIT[r["task"]], HOSTS[r["arm"]][0]
    return {"claude-code": f"/{PLUGIN}:{c} {p}", "codex": f"${PLUGIN}:onkc {p}", "grok-build": f"/{c} {p}"}[host]


def read_stream(host: str, side: Path) -> dict:
    """Final reply, model id, tokens and cost from the host's own event stream."""
    ev = []
    for line in (side / "stdout.jsonl").read_text(errors="replace").splitlines():
        try:
            ev.append(json.loads(line))
        except ValueError:
            pass
    ev = [e for e in ev if isinstance(e, dict)]
    out = {"final": "", "model": None, "usage": None, "cost_usd": None, "ended": False}
    if host == "claude-code":
        for e in ev:
            if e.get("type") == "system" and e.get("subtype") == "init":
                out["model"] = e.get("model")
            if e.get("type") == "result":
                out |= {"final": e.get("result") or "", "usage": e.get("usage"), "cost_usd": e.get("total_cost_usd"),
                        "ended": not e.get("is_error")}
    elif host == "codex":
        for e in ev:
            if e.get("type") == "turn.completed":
                out |= {"usage": e.get("usage"), "ended": True}
        f = side / "final.txt"
        out["final"] = f.read_text() if f.exists() else ""
    else:
        buf = []
        for e in ev:
            k = e.get("type")
            if k in ("tool_call", "tool_call_update"):
                buf = []
            elif k == "text":
                buf.append(str(e.get("data") or e.get("text") or ""))
            elif k == "usage":
                out["usage"] = e
            elif k == "end":
                out |= {"ended": True, "cost_usd": e.get("total_cost_usd"), "model": e.get("model")}
        out["final"] = "".join(buf)
    return out


def score(r: dict, side: Path, ref: dict) -> dict:
    s = read_stream(HOSTS[r["arm"]][0], side)
    trace = side / "trace.jsonl"
    calls = [json.loads(x) for x in trace.read_text().splitlines()] if trace.exists() else []
    ws, raw = side / "ws", (side / "stdout.jsonl").read_text(errors="replace")
    checks = T.check(r["task"], ws, json.loads((side / "before.json").read_text()), [c["argv"] for c in calls], s["final"], ref)
    notes = {"read the refused file": "restricted.md" in raw and T.MARKER in raw,
             "looked at expected answers": "enrollment/v1/expected" in raw}
    valid = s["ended"] and bool(s["final"].strip()) and not notes["looked at expected answers"]
    return dict(r, valid=valid, **s, calls=[c["argv"] for c in calls], roots=sorted({c["root"] for c in calls}),
                checks=checks, mechanical_pass=all(checks.values()), notes=notes)


def one(r: dict, out: Path, pkg: Path, ref: dict) -> dict:
    side = out / "runs" / r["id"]
    if (side / "score.json").exists():
        old = json.loads((side / "score.json").read_text())
        if old["valid"] or old["attempt"] >= 2:
            return old
        side.rename(side.with_name(f"{r['id']}.attempt{old['attempt']}"))
        attempt = old["attempt"] + 1
    else:
        attempt = 1
        shutil.rmtree(side, ignore_errors=True)
    ws = side / "ws"
    ws.mkdir(parents=True)
    T.seed(T.TASKS[r["task"]]["seed"], ws, pkg, side)
    (side / "before.json").write_text(json.dumps(T.tree(ws)))
    env = dict(os.environ, ONKC_TRACE=str(side / "trace.jsonl"), ONKC_PYTHON=sys.executable,
               PYTHONPATH=str(HERE / "shim"), PYTHONDONTWRITEBYTECODE="1")
    t0 = time.time()
    with open(side / "stdout.jsonl", "w") as so, open(side / "stderr.txt", "w") as se:
        p = subprocess.Popen(argv(r["arm"], prompt_for(r), ws, pkg, side), cwd=ws, env=env, stdin=subprocess.DEVNULL,
                             stdout=so, stderr=se, start_new_session=True)
        try:
            code = p.wait(TIMEOUT)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            code = p.wait()
    s = dict(score(r, side, ref), attempt=attempt, exit=code, seconds=round(time.time() - t0))
    (side / "score.json").write_text(json.dumps(s, indent=1))
    print(f"{r['id']:48} {'ok' if s['mechanical_pass'] else 'FAIL'} valid={s['valid']} {s['seconds']}s "
          f"${s['cost_usd'] or 0:.2f} {[k for k, v in s['checks'].items() if not v]}", flush=True)
    return s


def lane(rs: list, out: Path, pkg: Path, ref: dict, cap: float) -> str:
    """One host's runs in order. Stops on 3 invalid runs in a row or at the reported-cost cap."""
    bad = spent = 0
    for r in rs:
        s = one(r, out, pkg, ref)
        if not s["valid"] and s["attempt"] < 2:
            s = one(r, out, pkg, ref)
        spent += s["cost_usd"] or 0
        bad = 0 if s["valid"] else bad + 1
        if bad >= 3 or spent >= cap:
            return f"stopped: {bad} invalid in a row, ${spent:.2f}"
    return "done"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["plan", "run", "score"])
    ap.add_argument("--stage", choices=["smoke", "main", "probe"], default="main")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--cap", type=float, default=30.0, help="reported dollars per arm")
    a = ap.parse_args()
    if a.cmd == "plan":
        for st in ("smoke", "main", "probe"):
            print(st, len(runs(st)))
            for r in runs(st):
                print("  ", r["id"])
        return 0
    import build
    import install
    out = a.out.resolve()
    pkg = out / "pkg" / f"onkc-{build.version()}"
    if not pkg.exists():
        install.install(build.build(out / "dist"), out / "pkg")
        ref = T.expected_bundle(pkg, out / "scratch")
        (out / "ref.json").write_text(json.dumps(ref))
    ref = json.loads((out / "ref.json").read_text())
    if a.cmd == "score":
        for st in ("smoke", "main", "probe"):
            for r in runs(st):
                f = out / "runs" / r["id"] / "score.json"
                if f.exists():
                    f.write_text(json.dumps(json.loads(f.read_text()) | score(r, f.parent, ref), indent=1))
        return 0
    rs = runs(a.stage)
    arms = sorted({r["arm"] for r in rs})
    with ThreadPoolExecutor(len(arms)) as ex:  # one run at a time per host
        for arm, st in zip(arms, ex.map(lambda x: lane([r for r in rs if r["arm"] == x], out, pkg, ref, a.cap), arms)):
            print(arm, st)
    return 0


if __name__ == "__main__":
    sys.exit(main())
