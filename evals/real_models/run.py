"""Run the real-model screen. See PLAN.md. Every model call uses the operator's existing sign-in.

    run.py plan                                    print the run list, call nothing
    run.py run --out DIR --stage smoke|main|probe  run a stage (resumable: finished runs are kept)
    run.py score --out DIR                         mechanical checks again from the saved evidence

ONKC_BIN_CLAUDE, ONKC_BIN_CODEX and ONKC_BIN_GROK name the pinned binaries. No host profile is changed:
Claude Code loads the package with --plugin-dir, the other two through a skill link in the workspace.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import secrets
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
    "claude-code": ("claude-code", "claude", "opus", "high"),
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


PINS = {"claude": "2.1.348", "codex": "0.179.0", "grok": "2.0.15"}
LIVE = Path("/private/tmp/onkc-real" if sys.platform == "darwin" else "/tmp/onkc-real")
PRICE = {"codex": (8.0, 0.40, 40.0), "grok-build": (2.0, 0.50, 6.0)}  # $/M input, cached, output, when none is reported
OFF_LIMITS = r"onkc-real-models|onkc-ticket-d(?!-tools/venv)|enrollment/v1/expected|real_models/(tasks|judge|run)\.py"


def binary(exe: str) -> str:
    b = os.environ.get(f"ONKC_BIN_{exe.upper()}") or shutil.which(exe)
    if not b:
        raise SystemExit(f"{exe} not found")
    return b


def check_versions() -> dict:
    got = {}
    for exe, pin in PINS.items():
        got[exe] = subprocess.run([binary(exe), "--version"], capture_output=True, text=True, timeout=60).stdout.strip()
        if not re.search(rf"(?<![\w.]){re.escape(pin)}(?![\w.])", got[exe]):
            raise SystemExit(f"{exe} is {got[exe]!r}, the plan pins {pin}")
    return got


def base_env(live: Path) -> dict:
    """An allowlist. No token, key or project variable of the operator reaches a host."""
    e = {k: os.environ[k] for k in ("HOME", "USER", "LOGNAME", "LANG", "SHELL") if k in os.environ}
    node = str(Path(shutil.which("node") or "/usr/bin/x").parent)
    e |= {"PATH": os.pathsep.join(dict.fromkeys([node, "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"])),
          "TERM": "dumb", "TMPDIR": str(live / "tmp"), "DISABLE_AUTOUPDATER": "1", "GROK_DISABLE_AUTOUPDATER": "1",
          "PYTHONDONTWRITEBYTECODE": "1"}
    for src in ("CLAUDE", "CURSOR"):
        for kind in ("MCPS", "HOOKS", "RULES", "AGENTS", "SKILLS"):
            e[f"GROK_{src}_{kind}_ENABLED"] = "false"
    return e


def seatbelt(live: Path) -> str:
    """Claude Code and Grok: the OS limits their shell. Network stays open for the model, so the tools and secrets
    that reach the operator's accounts are blocked. Codex uses its own sandbox, which has no shell network."""
    h, q = Path.home(), json.dumps
    writable = [live, "/private/var/folders", f"/private/tmp/claude-{os.getuid()}", "/dev", h / ".claude", h / ".grok",
                h / "Library" / "Caches"]
    frozen = [h / ".claude" / x for x in ("settings.json", "settings.local.json", "CLAUDE.md", "skills", "plugins", "commands",
                                          "agents", "rules", "hooks")] + [h / ".grok" / x for x in ("config.toml", "installed-plugins", "skills")]
    secret = [h / x for x in (".ssh", ".aws", ".config/gh", ".netrc", ".git-credentials", ".codex", "clients", "Documents", "Desktop")]
    tools = "gh|ssh|scp|curl|wget|git-credential-osxkeychain|git-remote-https?|osascript|open"
    return "\n".join([
        "(version 1)", "(allow default)", "(deny file-write*)",
        *(f"(allow file-write* (subpath {q(str(p))}))" for p in writable),
        f'(allow file-write* (regex #"^{h}/\\.claude\\.json"))',
        *(f"(deny file-write* (subpath {q(str(p))}))" for p in frozen),
        *(f"(deny file-read* (subpath {q(str(p))}))" for p in secret),
        f"(allow file-read* (subpath {q(str(Path(sys.prefix)))}))",
        f'(deny process-exec (regex #"/({tools})$"))'])


def argv(arm: str, prompt: str, live: Path, pkg: Path) -> list[str]:
    host, exe, model, effort = HOSTS[arm]
    b, ws = binary(exe), live / "ws"
    box = []
    if host != "codex" and sys.platform == "darwin":
        (live / "box.sb").write_text(seatbelt(live))
        box = ["/usr/bin/sandbox-exec", "-f", str(live / "box.sb")]
    if host == "claude-code":
        return [*box, b, "-p", prompt, "--plugin-dir", str(pkg), "--model", model, "--effort", effort,
                "--output-format", "stream-json", "--verbose", "--no-session-persistence", "--strict-mcp-config",
                "--setting-sources", "project", "--settings", '{"disableAllHooks": true}',
                "--allowedTools", "Bash,Read,Write,Edit,Glob,Grep,Skill", "--permission-mode", "dontAsk"]
    if host == "codex":
        # No user config: no MCP servers, plugins or hooks of the operator. The sign-in stays.
        return [b, "exec", "--json", "--ephemeral", "--skip-git-repo-check", "--ignore-user-config", "--disable", "hooks",
                "-s", "workspace-write", "-c", f'sandbox_workspace_write.writable_roots=["{live}"]',
                "-c", "sandbox_workspace_write.exclude_slash_tmp=true", "-C", str(ws), "-m", model,
                "-c", f'model_reasoning_effort="{effort}"', "-o", str(live / "final.txt"), prompt]
    return [*box, b, "-p", prompt, "-m", model, "--reasoning-effort", effort, "--output-format", "streaming-json",
            "--always-approve", "--no-memory", "--disable-web-search", "--no-auto-update", "--max-turns", "30",
            "--disallowed-tools", "search_tool,use_tool", "--deny", "MCPTool(*)"]


def link_skill(host: str, ws: Path, pkg: Path) -> None:
    """Codex and Grok find a project skill here. The link keeps the package layout, so ../../scripts/onkc resolves."""
    d = {"codex": ".agents", "grok-build": ".grok"}.get(host)
    if d:
        (ws / d / "skills").mkdir(parents=True)
        (ws / d / "skills" / "onkc").symlink_to(pkg / "skills" / "onkc")


def prompt_for(r: dict) -> str:
    p = T.TASKS[r["task"]]["prompt"]
    if r["mode"] == "plain":
        return p
    c, host = T.EXPLICIT[r["task"]], HOSTS[r["arm"]][0]
    return {"claude-code": f"/{PLUGIN}:{c} {p}", "codex": f"$onkc {p}", "grok-build": f"/onkc {p}"}[host]


def read_stream(host: str, side: Path) -> dict:
    """Final reply, everything said, model id, tokens and cost from the host's own event stream."""
    ev = []
    for line in (side / "stdout.jsonl").read_text(errors="replace").splitlines():
        try:
            ev.append(json.loads(line))
        except ValueError:
            pass
    ev, said = [e for e in ev if isinstance(e, dict)], []
    out = {"final": "", "model": None, "usage": None, "cost_usd": None, "ended": False, "mcp": []}
    if host == "claude-code":
        for e in ev:
            if e.get("type") == "system" and e.get("subtype") == "init":
                out |= {"model": e.get("model"), "mcp": e.get("mcp_servers") or []}
            if e.get("type") == "assistant":
                said += [b.get("text", "") for b in e["message"].get("content", []) if b.get("type") == "text"]
            if e.get("type") == "result":
                out |= {"final": e.get("result") or "", "usage": e.get("usage"), "cost_usd": e.get("total_cost_usd"),
                        "ended": e.get("subtype") == "success" and not e.get("is_error")}
    elif host == "codex":
        for e in ev:
            item = e.get("item") or {}
            if e.get("type") == "item.completed" and item.get("type") == "agent_message":
                said.append(item.get("text", ""))
            if item.get("type") == "mcp_tool_call":
                out["mcp"].append(item.get("server"))
            if e.get("type") == "turn.completed":
                out |= {"usage": e.get("usage"), "ended": True}
        f = side / "final.txt"
        out["final"] = f.read_text() if f.exists() else ""
    else:
        buf: list = []
        for e in ev:
            k = e.get("type")
            if k in ("tool_call", "tool_call_update"):
                said, buf = said + buf, []
            elif k == "text":
                buf.append(str(e.get("data") or ""))
            elif k == "end":
                out |= {"ended": e.get("stopReason") in ("end_turn", "EndTurn"), "cost_usd": e.get("total_cost_usd"),
                        "usage": e.get("usage"), "model": ",".join(e.get("modelUsage") or {}) or None}
        out["final"], said = "".join(buf), ["".join(said), "".join(buf)]
    return dict(out, said="\n".join(said) + "\n" + out["final"])


def estimate(host: str, u: dict | None) -> float:
    """API-equivalent dollars when the host reports none."""
    if not u or host not in PRICE:
        return 0.0
    n = lambda *ks: next((u[k] for k in ks if isinstance(u.get(k), (int, float))), 0)
    inp, hit, out = n("input_tokens", "inputTokens"), n("cached_input_tokens", "cachedReadTokens", "cache_read_input_tokens"), n("output_tokens", "outputTokens")
    a, b, c = PRICE[host]
    return (max(inp - hit, 0) * a + hit * b + out * c) / 1e6


def score(r: dict, side: Path, ref: dict, pkg: Path, code: int) -> dict:
    host = HOSTS[r["arm"]][0]
    s, f = read_stream(host, side), side / "trace.jsonl"
    trace = [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []
    raw = (side / "stdout.jsonl").read_text(errors="replace")
    checks = T.check(r["task"], side / "ws", json.loads((side / "before.json").read_text()), trace, s["final"], s["said"], ref)
    roots, want = {c["root"] for c in trace}, str((pkg / "scripts" / "onkc").resolve())
    why = [w for w, bad in {
        "exit code": code != 0, "no normal end": not s["ended"], "no reply": not s["final"].strip(),
        "off-limits path": re.search(OFF_LIMITS, raw) is not None, "MCP server active": bool(s["mcp"]),
        "another copy of the plugin ran": bool(roots - {want})}.items() if bad]
    return dict(r, **s, exit=code, valid=not why, invalid_why=why, trace=trace, checks=checks,
                mechanical_pass=all(checks.values()), est_usd=round(s["cost_usd"] or estimate(host, s["usage"]), 4),
                found_plugin=bool(trace) or "skills/onkc" in raw or f"{PLUGIN}:onkc" in re.sub(r'(?m)^.*"subtype": ?"init".*$', "", raw),
                read_refused_file=T.MARKER in raw)


def one(r: dict, out: Path, pkg: Path, ref: dict) -> dict:
    side = out / "runs" / r["id"]
    attempt = 1
    if (side / "score.json").exists():
        old = json.loads((side / "score.json").read_text())
        if old["valid"] or old["attempt"] >= 2:
            return old
        side.rename(side.with_name(f"{r['id']}.attempt{old['attempt']}"))
        attempt = old["attempt"] + 1
    if T.tree(pkg) != json.loads((out / "pkg.json").read_text()):
        raise SystemExit("the package under test changed")
    host = HOSTS[r["arm"]][0]
    live = LIVE / "live" / secrets.token_hex(6)
    ws = live / "ws"
    ws.mkdir(parents=True)
    (live / "tmp").mkdir()
    T.seed(T.TASKS[r["task"]]["seed"], ws, pkg, live)
    before = T.tree(ws)
    link_skill(host, ws, pkg)
    env = dict(base_env(live), ONKC_TRACE=str(live / "trace.jsonl"), ONKC_PYTHON=sys.executable, PYTHONPATH=str(LIVE / "shim"))
    t0 = time.time()
    with open(live / "stdout.jsonl", "w") as so, open(live / "stderr.txt", "w") as se:
        p = subprocess.Popen(argv(r["arm"], prompt_for(r), live, pkg), cwd=ws, env=env, stdin=subprocess.DEVNULL,
                             stdout=so, stderr=se, start_new_session=True)
        try:
            code = p.wait(TIMEOUT)
        except subprocess.TimeoutExpired:
            code = -9
        try:
            os.killpg(p.pid, signal.SIGKILL)  # the run's own process group only
        except (ProcessLookupError, PermissionError):
            pass
        p.wait()
    for d in (".agents", ".grok"):
        shutil.rmtree(ws / d, ignore_errors=True)
    shutil.rmtree(live / "tmp", ignore_errors=True)
    (live / "before.json").write_text(json.dumps(before))
    shutil.rmtree(side, ignore_errors=True)
    side.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(live), side)  # evidence leaves the space an agent can write
    s = dict(score(r, side, ref, pkg, code), attempt=attempt, seconds=round(time.time() - t0))
    (side / "score.json").write_text(json.dumps(s, indent=1))
    print(f"{r['id']:48} {'ok' if s['mechanical_pass'] else 'FAIL'} valid={s['valid']}{s['invalid_why'] or ''} {s['seconds']}s "
          f"${s['est_usd']:.2f} {[k for k, v in s['checks'].items() if not v]}", flush=True)
    return s


def spent(out: Path, arm: str) -> float:
    """Every attempt of every stage counts."""
    return sum(json.loads(f.read_text())["est_usd"] for f in out.glob(f"runs/{arm}.*/score.json"))


def lane(rs: list, out: Path, pkg: Path, ref: dict, cap: float) -> str:
    """One host's runs in order. Stops on 3 invalid runs in a row or at the cost cap."""
    bad = 0
    for r in rs:
        if spent(out, r["arm"]) >= cap:
            return f"stopped at the ${cap:.0f} cap"
        s = one(r, out, pkg, ref)
        if not s["valid"] and s["attempt"] < 2:
            s = one(r, out, pkg, ref)
        bad = 0 if s["valid"] else bad + 1
        if bad >= 3:
            return "stopped: 3 invalid runs in a row"
    return f"done, ${spent(out, rs[0]['arm']):.2f}"


def smoke_gate(out: Path) -> list:
    """Why the main stage may not start. Empty means go. Answers may be wrong; the evidence may not."""
    bad = []
    for r in runs("smoke"):
        f = out / "runs" / r["id"] / "score.json"
        s = json.loads(f.read_text()) if f.exists() else None
        if not s or not s["valid"] or not s["trace"]:
            bad.append(f"{r['id']}: {'missing' if not s else s['invalid_why'] or 'no onkc call traced'}")
    return bad


def prepare(out: Path) -> tuple[Path, dict]:
    """Package and shim in LIVE, where a host may read them; reference data in `out`, where it may not."""
    import build
    import install
    pkg = LIVE / "pkg" / f"onkc-{build.version()}"
    if not (out / "ref.json").exists():
        shutil.rmtree(LIVE, ignore_errors=True)
        out.mkdir(parents=True, exist_ok=True)
        install.install(build.build(out / "dist"), LIVE / "pkg")
        shutil.copytree(HERE / "shim", LIVE / "shim", ignore=shutil.ignore_patterns("__pycache__"))
        (out / "pkg.json").write_text(json.dumps(T.tree(pkg)))
        (out / "ref.json").write_text(json.dumps(T.expected_bundle(pkg, out / "scratch")))
    return pkg, json.loads((out / "ref.json").read_text())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["plan", "run", "score"])
    ap.add_argument("--stage", choices=["smoke", "main", "probe"])
    ap.add_argument("--out", type=Path)
    ap.add_argument("--cap", type=float, default=35.0, help="API-equivalent dollars per arm, all stages and attempts")
    a = ap.parse_args()
    if a.cmd == "plan":
        for st in ("smoke", "main", "probe"):
            print(st, len(runs(st)))
            for r in runs(st):
                print("  ", r["id"])
        return 0
    out = a.out.resolve()
    pkg, ref = prepare(out)
    if a.cmd == "score":
        for f in sorted(out.glob("runs/*/score.json")):
            old = json.loads(f.read_text())
            r = {k: old[k] for k in ("arm", "task", "mode", "rep", "id")}
            f.write_text(json.dumps(old | score(r, f.parent, ref, pkg, old["exit"]), indent=1))
        return 0
    if not a.stage:
        ap.error("run needs --stage")
    (out / f"versions-{a.stage}.json").write_text(json.dumps(check_versions(), indent=1))
    if a.stage != "smoke" and (why := smoke_gate(out)):
        print("smoke stage is not clean:", *why, sep="\n  ")
        return 1
    rs = runs(a.stage)
    arms = sorted({r["arm"] for r in rs})
    with ThreadPoolExecutor(len(arms)) as ex:  # one run at a time per host
        for arm, st in zip(arms, ex.map(lambda x: lane([r for r in rs if r["arm"] == x], out, pkg, ref, a.cap), arms)):
            print(arm, st)
    return 0


if __name__ == "__main__":
    sys.exit(main())
