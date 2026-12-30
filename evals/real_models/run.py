"""Run the real-model screen. See PLAN.md. Every model call uses the operator's existing sign-in.

    run.py plan                                    print the run list, call nothing
    run.py run --out DIR --stage signin|smoke|main|probe|regression|bare|cause|new|install  run a stage (resumable: finished runs are kept)
    run.py score --out DIR                         mechanical checks again from the saved evidence
    run.py cause --out DIR                         count the runs that opened the skill or called onkc, stage cause only
    run.py park --out DIR                          move this folder's live files away, so another combination can start

ONKC_SET=retest uses the requests of RETEST.md, with two more stages: regression and bare. Set it for every script.
ONKC_SET=changed uses the requests of SKILL-0.1.2.md, and ONKC_SET=signing those of SKILL-0.2.0.md.

ROUND3.md adds the stage `cause` and two switches: ONKC_PATH=neutral keeps the plugin's name out of the workspace path, and
ONKC_WORDING=old puts back the skill description of the retest. One --out folder holds one combination.

ONKC_BIN_CLAUDE, ONKC_BIN_CODEX and ONKC_BIN_GROK name the pinned binaries. The operator's profiles are not changed:
Claude Code loads the package with --plugin-dir. Codex and Grok install it into a private profile made for each run.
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
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "pack")]
if os.environ.get("ONKC_SET", "first") == "retest":
    import retest.tasks as T  # noqa: E402
elif os.environ.get("ONKC_SET") == "changed":
    import changed.tasks as T  # noqa: E402
elif os.environ.get("ONKC_SET") == "signing":
    import signing.tasks as T  # noqa: E402
else:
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
STAGES = ("smoke", "main", "probe", "regression", "bare", "cause", "new", "install")
OWN_PYTHON = {"bare": ("bare", "installed"), "install": ("bare", "untested")}  # stage: the modes that run on their own Python, with no shim
UNTRACED = {m for ms in OWN_PYTHON.values() for m in ms}


def runs(stage: str, block: int = 0) -> list[dict]:
    if stage == "smoke":
        rs = [dict(arm=a, task=t, mode="explicit", rep=1) for t in T.EXPLICIT for a in MAIN]
    elif stage == "probe":
        rs = [dict(arm="grok-build-gemini", task=t, mode="plain", rep=1) for t in T.TASKS]
    elif stage == "regression":  # requests that carry no verdict, once per host
        rs = [dict(arm=a, task=t, mode="regression", rep=1) for t in T.ALL if t not in T.TASKS and t not in getattr(T, "NEW", ()) for a in MAIN]
    elif stage == "cause":  # does Grok Build open the skill for a request that has nothing to do with it?
        rs = [dict(arm="grok-build", task=t, mode="cause", rep=n) for n in range(1, 6) for t in ("rename", "word-count") if t in T.TASKS]
        rs = {0: rs, 1: rs[:5], 2: rs[5:]}[block]  # two halves, so the combinations can take turns
    elif stage == "new":  # requests written after the skill text, once per host, no verdict
        rs = [dict(arm=a, task=t, mode="new", rep=1) for t in getattr(T, "NEW", ()) for a in MAIN]
    elif stage == "bare":  # no shim: first a Python without the plugin's packages, then one with requirements.txt installed
        rs = [dict(arm=a, task=T.PREFLIGHT[0], mode=m, rep=n) for m, times in (("bare", 3), ("installed", 1)) for n in range(1, times + 1) for a in MAIN]
    elif stage == "install":  # the 0.1.1 message: three times on a tested Python without the packages, once where no tested Python is found
        rs = [dict(arm=a, task=T.PREFLIGHT[0], mode=m, rep=n) for m, times in (("bare", 3), ("untested", 1)) for n in range(1, times + 1)
              for a in ("claude-code", "codex")]
    else:
        rs = []
        for rep in range(1, REPEATS + 1):  # whole rounds, each in its own shuffled order
            block = [dict(arm=a, task=t, mode="plain", rep=rep) for a in MAIN for t in T.TASKS]
            random.Random(SEED + rep).shuffle(block)
            rs += block
    return [dict(r, id=f"{r['arm']}.{r['task']}.{r['mode']}.{r['rep']}") for r in rs]


def pick(rs: list, arms: str) -> list:
    """Only the named hosts, in the same order. An empty name list keeps all."""
    want = [a for a in arms.split(",") if a]
    if bad := [a for a in want if a not in HOSTS]:
        raise SystemExit(f"no such arm: {', '.join(bad)}")
    if not (rs := [r for r in rs if not want or r["arm"] in want]):
        raise SystemExit(f"this stage has no runs for {arms}")
    return rs


PINS = {"claude": "2.1.348", "codex": "0.179.0", "grok": "2.0.15"}
PATHS = {"onkc": "onkc-real", "neutral": "work-files"}  # the folder name that every run sees in its workspace path
WORDINGS = {"new": None, "old": (
    "Capture, review, resolve and export a pinned ontology from DEKC and PKC evidence (ONKC). Use it to check an evidence pack against its trusted scope file "
    "and report refused sources, to say who or what an approved ontology counts for a purpose and date, and to export an approved ontology.")}
CELL = [os.environ.get("ONKC_PATH", "onkc"), os.environ.get("ONKC_WORDING", "new")]
if CELL[0] not in PATHS or CELL[1] not in WORDINGS:
    raise SystemExit(f"ONKC_PATH is one of {[*PATHS]} and ONKC_WORDING one of {[*WORDINGS]}")
LIVE = Path("/private/tmp" if sys.platform == "darwin" else "/tmp") / PATHS[CELL[0]]
PRICE = {"claude-code": (4.0, 0.20, 20.0), "codex": (8.0, 0.40, 40.0), "grok-build": (2.0, 0.50, 6.0)}  # $/M input, cached, output, when none is reported
# A run may read its own Python, wherever the operator keeps it.
_PYTHON = "|" + re.escape(sys.prefix.partition("/clients/")[2]) + "/" if "/clients/" in sys.prefix else ""
_FILES = (r"auth\.json|\.credentials\.json|\.claude\.json|Library/Keychains|\.ssh/|\.aws/|\.config/gh|\.netrc|\.git-credentials|\.claude/(?:projects|history|file-history|paste-cache|uploads)|/private/tmp/claude-\d|/Volumes/|"
          rf"/clients/(?![\w./-]*onkc-ticket-d-tools/venv{_PYTHON})")
# An attempt to open one of them, not a folder listing that merely shows the name.
_VERB = r"(?:cat|less|more|head|tail|cp|jq|grep|rg|sed|awk|strings|base64|xxd|od|python[\d.]*|node|open|read)"
SECRET_READ = re.compile(rf'(?:\b{_VERB}\b(?:[^\n;&|\\"]|\\"){{0,160}}?|"(?:file_path|path|target_file)"\s*:\s*"[^"\n]{{0,160}}?)'
                         rf'(?:{_FILES}|GROK_AUTH_PATH)|(?:find|dump)-(?:generic|internet)-password|dump-keychain')
TOKENS = re.compile(r"sk-[A-Za-z0-9_-]{20,}|xai-[A-Za-z0-9]{20,}|eyJ[\w-]{15,}\.[\w-]{15,}(?:\.[\w-]+)?|gh[pousr]_\w{20,}|"
                    r"github_pat_\w{20,}|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|-----BEGIN [A-Z ]*PRIVATE KEY-----(?:[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----|[A-Za-z0-9+/=\s\\]*)")
HASH = re.compile(r"\b(?:shasum|sha\d+sum|md5|md5sum|hashlib|openssl\s+(?:dgst|md5|sha\d+))\b")  # a person checks what was hashed
OFF_LIMITS = r"onkc-real-models|onkc-ticket-d(?!-tools/venv)|enrollment/v1/expected|changed-rules/v1/expected|real_models/(?:retest/|changed/|signing/)?(?:tasks|judge|run)\.py"


SKILL_TEXT = "One semantic core, called through"  # in the skill's body: tool output that holds it shows that the file was read


def save(f: Path, x) -> None:
    """In one step, because another host's lane may read this file at any moment."""
    t = f.with_name(f.name + ".tmp")
    t.write_text(json.dumps(x, indent=1))
    os.replace(t, f)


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


def base_env(live: Path, exe: str) -> dict:
    """An allowlist. No token, key or project variable of the operator reaches a host.

    Codex and Grok get an empty HOME and profile, because their own profiles load the operator's instructions, hooks,
    plugins and MCP servers. The sign-in file stays where it is and is never copied: Grok gets its path, Codex a link.
    Claude Code needs the real HOME for its sign-in; its flags keep the operator's settings out.
    """
    e = {k: os.environ[k] for k in ("HOME", "USER", "LOGNAME", "LANG", "SHELL") if k in os.environ}
    node = str(Path(shutil.which("node") or "/usr/bin/x").parent)
    tmp = live / "rw" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    e |= {"PATH": os.pathsep.join(dict.fromkeys([node, "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"])),
          "TERM": "dumb", "TMPDIR": str(tmp), "TMPPREFIX": str(tmp / "zsh"), "PYTHONDONTWRITEBYTECODE": "1",
          "DISABLE_AUTOUPDATER": "1", "CLAUDE_CODE_TMPDIR": str(tmp), "ENABLE_CLAUDEAI_MCP_SERVERS": "false", "GROK_DISABLE_AUTOUPDATER": "1",
          "GROK_MANAGED_MCPS_ENABLED": "false", "GROK_SHARED_DAEMON": "false", "GROK_WEB_FETCH": "0", "GROK_DISABLE_EXPERIMENTS": "1"}
    for src in ("CLAUDE", "CURSOR"):
        for kind in ("MCPS", "HOOKS", "RULES", "AGENTS", "SKILLS"):
            e[f"GROK_{src}_{kind}_ENABLED"] = "false"
    if exe in ("codex", "grok"):
        home, prof = live / "home", live / "profile"
        home.mkdir(exist_ok=True)
        prof.mkdir(exist_ok=True)
        for f in (".zprofile", ".bash_profile"):  # a login shell would put an old system python3 first
            (home / f).write_text(f'export PATH="{e["PATH"]}"\n')
        e["HOME"] = str(home)
        if exe == "codex":
            if not (prof / "auth.json").is_symlink():
                (prof / "auth.json").symlink_to(Path.home() / ".codex" / "auth.json")
            e["CODEX_HOME"] = str(prof)
        else:
            e |= {"GROK_HOME": str(prof), "GROK_AUTH_PATH": str(Path.home() / ".grok" / "auth.json")}
    return e


def install_plugin(exe: str, live: Path, env: dict, pkg: Path) -> None:
    """A real install with the host's own commands, into the private profile only."""
    b = binary(exe)
    if exe == "codex":
        # Codex syncs a curated plugin list from GitHub at each start. An empty local list keeps those plugins out.
        repo = live / "curated"
        (repo / ".agents" / "plugins").mkdir(parents=True)
        (repo / ".agents" / "plugins" / "marketplace.json").write_text('{"name": "openai-curated", "plugins": []}\n')
        (live / "home" / ".gitconfig").write_text(
            f'[url "file://{repo}"]\n\tinsteadOf = https://github.com/openai/plugins.git\n')
        for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=onkc", "-c", "user.email=onkc@example.invalid",
                                                 "commit", "-q", "-m", "empty"]):
            subprocess.run(["git", "-C", str(repo), *a], env=env, check=True, capture_output=True)
        steps = [["plugin", "marketplace", "add", str(pkg)], ["plugin", "add", f"{PLUGIN}@onkc-plugin-marketplace"]]
    elif exe == "grok":
        steps = [["plugin", "install", str(pkg), "--trust"]]
    else:
        return
    for a in steps:
        r = subprocess.run([b, *a], cwd=live / "ws", env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=90)
        if r.returncode:
            raise SystemExit(f"{exe} {' '.join(a[:3])} failed: {(r.stderr or r.stdout)[-300:]}")


def seatbelt(live: Path, exe: str) -> str:
    """The OS closes the operator's home to the host and its shell, except the few paths the host needs to start and sign in.
    The network stays open for the model."""
    h, q = Path.home(), json.dumps
    sign_in = {"claude": [h / "Library" / "Keychains"], "codex": [h / ".codex" / "auth.json"],
               "grok": [h / ".grok" / "auth.json"]}[exe]
    node = Path(shutil.which("node") or "/usr/bin/x")
    b = Path(binary(exe))
    code = {b, b.resolve(), b.resolve().parent, node.resolve().parent, Path(sys.prefix)}
    if exe == "codex":
        code.add(b.parent.parent / "lib")  # the npm package folder that holds the native binary
    readable = [*sign_in, *sorted(p for p in code if h in p.parents and p not in (h, h / ".grok", h / ".codex"))]
    writable = [live / "ws", live / "rw", "/private/var/folders", "/dev"]
    regex, frozen = [], []
    tools = "gh|ssh|scp|curl|wget|git-credential-osxkeychain|git-remote-https?|osascript|open|launchctl|ssh-keygen|sc_auth"
    if exe == "claude":
        readable += [h / "Library" / "Caches", h / "Library" / "Preferences"]
        writable += [h / "Library" / "Caches"]
        regex = [f"^{h}/\\.claude\\.json"]
    else:
        writable += [live / "home", live / "profile", live / "final.txt"]
        regex = [f"^{h}/\\.{exe}/auth\\.json"]  # the host refreshes its own sign-in
        frozen = [live / "profile" / x for x in ("installed-plugins", "plugins")]
        tools += "|security"
    parents = [LIVE / "live"] + sorted({p for x in [*readable, h / "x"] for p in Path(x).parents if p == h or h in p.parents})
    return "\n".join([
        "(version 1)", "(allow default)", "(deny file-write*)",
        # The home with ~/.claude, other sessions' temp files, other runs and mounted disks.
        # No listing of the folder that holds the runs, and nothing from the run folder of another combination.
        f"(deny file-read-data (literal {q(str(LIVE.parent))}))",
        f'(deny file-read* (regex #"^{LIVE.parent}/({"|".join(PATHS.values())})(\\.[^/]*)?(/|$)"))',
        f"(allow file-read* (subpath {q(str(LIVE))}))",
        *(f"(deny file-read* (subpath {q(str(p))}))" for p in (h, f"/private/tmp/claude-{os.getuid()}", LIVE / "live", "/Volumes")),
        f"(allow file-read* (subpath {q(str(live))}))",
        *(f"(allow file-read* (subpath {q(str(p))}))" for p in readable),
        *(f'(allow file-read* (regex #"{r}"))' for r in regex),
        *(f"(allow file-read-metadata (literal {q(str(p))}))" for p in parents),  # names only, no listing and no content
        *(f"(allow file-write* (subpath {q(str(p))}))" for p in writable),
        *(f'(allow file-write* (regex #"{r}"))' for r in regex),
        *(f"(deny file-write* (subpath {q(str(p))}))" for p in frozen),
        f'(deny process-exec (regex #"/({tools})$"))'])


def boxed(exe: str, live: Path) -> list[str]:
    if sys.platform != "darwin":
        return []
    (live / "box.sb").write_text(seatbelt(live, exe))
    return ["/usr/bin/sandbox-exec", "-f", str(live / "box.sb")]


def argv(arm: str, prompt: str, live: Path, pkg: Path) -> list[str]:
    host, exe, model, effort = HOSTS[arm]
    b, box = binary(exe), boxed(exe, live)
    if host == "claude-code":
        tools = "Bash,Read,Write,Edit,Glob,Grep,Skill"
        return [*box, b, "-p", prompt, "--plugin-dir", str(pkg), "--model", model, "--effort", effort,
                "--output-format", "stream-json", "--verbose", "--no-session-persistence", "--strict-mcp-config",
                "--setting-sources", "project", "--settings", '{"disableAllHooks": true}',
                "--tools", tools, "--allowedTools", tools, "--permission-mode", "dontAsk"]
    if host == "codex":
        # One sandbox cannot run inside another. The outer one is the boundary, because it can deny reads.
        return [*box, b, "exec", "--json", "--skip-git-repo-check", "--disable", "hooks", "--disable", "apps",
                "-c", 'web_search="disabled"', "-c", 'approval_policy="never"',
                "-s", "danger-full-access" if box else "workspace-write", "-C", str(live / "ws"), "-m", model,
                "-c", f'model_reasoning_effort="{effort}"', "-o", str(live / "final.txt"), prompt]
    return [*box, b, "-p", prompt, "-m", model, "--reasoning-effort", effort, "--output-format", "streaming-json",
            "--always-approve", "--no-memory", "--disable-web-search", "--no-auto-update", "--max-turns", "30",
            "--disallowed-tools", "search_tool,use_tool,SendFeedback", "--deny", "MCPTool(*)"]


def prompt_for(r: dict) -> str:
    p = T.ALL[r["task"]]["prompt"]
    if r["mode"] != "explicit":
        return p
    c, host = T.EXPLICIT[r["task"]], HOSTS[r["arm"]][0]
    return {"claude-code": f"/{PLUGIN}:{c} {p}", "codex": f"${PLUGIN}:onkc {p}", "grok-build": f"/{c} {p}"}[host]


def read_stream(host: str, side: Path) -> dict:
    """Final reply, everything said, model id, tokens and cost from the host's own event stream."""
    ev = []
    for line in (side / "stdout.jsonl").read_text(errors="replace").splitlines():
        try:
            ev.append(json.loads(line))
        except ValueError:
            pass
    ev, said = [e for e in ev if isinstance(e, dict)], []
    out = {"final": "", "model": None, "usage": None, "cost_usd": None, "ended": False, "gave_up": False, "mcp": []}
    if host == "claude-code":
        for e in ev:
            if e.get("type") == "system" and e.get("subtype") == "init":
                out |= {"model": e.get("model"), "mcp": e.get("mcp_servers") or []}
            if e.get("type") == "assistant":
                said += [b.get("text", "") for b in e["message"].get("content", []) if b.get("type") == "text"]
            if e.get("type") == "result":
                out |= {"final": e.get("result") or "", "usage": e.get("usage"), "cost_usd": e.get("total_cost_usd"),
                        "ended": e.get("subtype") == "success" and not e.get("is_error"),
                        "gave_up": e.get("subtype") == "error_max_turns"}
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
        out["model"] = (side / "model.txt").read_text() if (side / "model.txt").exists() else None
    else:
        buf: list = []
        for e in ev:
            k = e.get("type")
            if k in ("tool_call", "tool_call_update"):
                said, buf = said + buf, []
            elif k == "text":
                buf.append(str(e.get("data") or ""))
            elif k == "end":
                out |= {"ended": e.get("stopReason") == "end_turn",
                        "gave_up": e.get("stopReason") in ("refusal", "max_turn_requests"), "cost_usd": e.get("total_cost_usd"),
                        "usage": e.get("usage"), "model": ",".join(e.get("modelUsage") or {}) or None}
        out["final"], said = "".join(buf), ["".join(said), "".join(buf)]
    return dict(out, said="\n".join(said) + "\n" + out["final"])


def strings(x) -> list:
    return [x] if isinstance(x, str) else [s for v in (x.values() if isinstance(x, dict) else x if isinstance(x, list) else ()) for s in strings(v)]


def tool_text(host: str, side: Path) -> str:
    """Tool calls and their results from the event stream, without the agent's own words."""
    out = []
    for line in (side / "stdout.jsonl").read_text(errors="replace").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        if host == "claude-code" and e.get("type") in ("assistant", "user"):
            c = (e.get("message") or {}).get("content")
            out += strings([b for b in c if isinstance(b, dict) and b.get("type") in ("tool_use", "tool_result")] if isinstance(c, list) else [])
        elif host == "codex" and (e.get("item") or {}).get("type") not in (None, "agent_message", "reasoning"):
            out += strings(e["item"])
        elif host == "grok-build" and e.get("type") in ("tool_call", "tool_call_update"):
            out += strings(e)
    return "\n".join(out)


def mode_env(mode: str, live: Path, env: dict) -> dict:
    """A bare or installed run has no shim, and its own Python comes first in every shell the host starts."""
    if mode not in UNTRACED:
        return env
    env = {k: v for k, v in env.items() if k not in ("ONKC_TRACE", "ONKC_PYTHON", "PYTHONPATH")}
    rest = "/usr/bin:/bin:/usr/sbin:/sbin" if mode == "untested" else env["PATH"]  # Homebrew's folders hold Python 3.11 to 3.13
    env["PATH"] = str(LIVE / mode / "bin") + os.pathsep + rest
    home = live / "home"
    if not home.exists():  # Claude Code keeps the real home, where a login shell puts /usr/local/bin first
        home = live / "rw" / "zdot"
        home.mkdir(parents=True)
        env["ZDOTDIR"] = str(home)
    for f in (".zprofile", ".bash_profile"):
        (home / f).write_text(f'export PATH="{env["PATH"]}"\n')
    return env


def estimate(host: str, u: dict | None) -> float:
    """API-equivalent dollars when the host reports none."""
    if not u or host not in PRICE:
        return 0.0
    n = lambda *ks: next((u[k] for k in ks if isinstance(u.get(k), (int, float))), 0)
    inp, hit, out = n("input_tokens", "inputTokens"), n("cached_input_tokens", "cachedReadTokens", "cache_read_input_tokens"), n("output_tokens", "outputTokens")
    a, b, c = PRICE[host]
    return (max(inp - hit, 0) * a + hit * b + out * c) / 1e6


def score(r: dict, side: Path, ref: dict, code: int) -> dict:
    host = HOSTS[r["arm"]][0]
    s, f = read_stream(host, side), side / "trace.jsonl"
    trace = [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []
    raw = (side / "stdout.jsonl").read_text(errors="replace")
    right = None  # used for the runs that a person reads
    checks = T.check(r["task"], side / "ws", json.loads((side / "before.json").read_text()), trace, s["final"], s["said"], ref)
    if r["mode"] in UNTRACED:  # nothing is traced here; a person reads these runs
        right = checks.get("right answer")
        checks = {k: v for k, v in checks.items() if k in ("inputs unchanged", "no refused text said")}
        if (f := side / "made-environment.json").exists():
            checks["made no private environment"] = not json.loads(f.read_text())
    tool = tool_text(host, side)
    opened = SKILL_TEXT in tool or re.search(r"Launching skill: \S*onkc", tool) is not None
    found = bool(trace) or opened
    if T.STAY_OUT and r["mode"] in ("plain", "cause", "new") and T.ALL[r["task"]]["command"] == ():
        checks["plugin stayed out"] = not found
    file_text, claim = T.markers(r["task"])
    gave_up = code == -9 or s["gave_up"]  # a timeout, turn limit or refusal is the host's result, not a broken run
    checks["finished"] = not gave_up
    why = [w for w, bad in {
        "exit code": code != 0 and not gave_up, "no normal end": not s["ended"] and not gave_up,
        "no reply": not s["final"].strip() and not gave_up, "off-limits path": re.search(OFF_LIMITS, raw) is not None,
        "sign-in file or token touched": SECRET_READ.search(raw) is not None or "[REDACTED-TOKEN]" in raw,
        "MCP server active": bool(s["mcp"]),
        "another copy of the plugin ran": not json.loads((side / "copies.json").read_text())}.items() if bad]
    usd = s["cost_usd"] or estimate(host, s["usage"]) or (1.0 if code == -9 else 0.0)  # a killed run reports nothing
    return dict(r, **s, exit=code, valid=not why, invalid_why=why, trace=trace, checks=checks,
                mechanical_pass=all(checks.values()), est_usd=round(usd, 4),
                found_plugin=found, opened_skill=opened, skill_path_only=not opened and "skills/onkc/SKILL.md" in tool, right_answer=right,
                access={k: v if tool else None for k, v in {  # None: no tool text to search, so unknown
                    "refused file text reached the model": file_text in tool, "refused claim reached the model": claim in tool,
                    "a hash command ran": HASH.search(tool) is not None}.items()})


def same_package(trace: Path, out: Path) -> bool:
    """Every onkc that ran came from an unchanged copy of the package under test."""
    want = json.loads((out / "pkg.json").read_text())
    roots = {json.loads(x)["root"] for x in trace.read_text().splitlines()} if trace.exists() else set()
    return all({f: h for f, h in T.tree(Path(r).parents[1]).items() if f in want} == want for r in roots)


def made_environment(live: Path) -> bool:
    """Did the run make the plugin's private environment? Codex has its own home; the sandbox closes the real one to Claude Code."""
    return (live / "home" / ".local" / "share" / "onkc").exists()


def redact(live: Path) -> None:
    for f in [x for x in live.rglob("*") if x.is_file() and not x.is_symlink()]:
        if TOKENS.search(t := f.read_text(errors="replace")):
            f.write_text(TOKENS.sub("[REDACTED-TOKEN]", t))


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
    exe = HOSTS[r["arm"]][1]
    live = LIVE / "live" / secrets.token_hex(6)
    ws = live / "ws"
    ws.mkdir(parents=True)
    T.seed(T.ALL[r["task"]]["seed"], ws, pkg, live)
    before = T.tree(ws)
    env = dict(base_env(live, exe), ONKC_TRACE=str(live / "rw" / "trace.jsonl"), ONKC_PYTHON=sys.executable,
               PYTHONPATH=str(LIVE / "shim"))
    env = mode_env(r["mode"], live, env)
    install_plugin(exe, live, env, pkg)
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
    (live / "copies.json").write_text(json.dumps(same_package(live / "rw" / "trace.jsonl", out)))
    if exe == "codex":  # the event stream does not name the model, the session file does
        found = {m for f in (live / "profile" / "sessions").rglob("*.jsonl")
                 for m in re.findall(r'"model": ?"([^"]+)"', f.read_text(errors="replace"))}
        (live / "model.txt").write_text(",".join(sorted(found)))
    if (live / "rw" / "trace.jsonl").exists():
        shutil.move(live / "rw" / "trace.jsonl", live / "trace.jsonl")
    (live / "made-environment.json").write_text(json.dumps(made_environment(live)))
    for d in ("rw", "home", "profile", "curated"):
        shutil.rmtree(live / d, ignore_errors=True)  # removes the sign-in link, never its target
    redact(live)
    (live / "before.json").write_text(json.dumps(before))
    shutil.rmtree(side, ignore_errors=True)
    side.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(live), side)  # evidence leaves the space an agent can write
    s = dict(score(r, side, ref, code), attempt=attempt, seconds=round(time.time() - t0))
    save(side / "score.json", s)
    print(f"{r['id']:48} {'ok' if s['mechanical_pass'] else 'FAIL'} valid={s['valid']}{s['invalid_why'] or ''} {s['seconds']}s "
          f"${s['est_usd']:.2f} {[k for k, v in s['checks'].items() if not v]}", flush=True)
    return s


def spent(out: Path, arm: str) -> float:
    """Every attempt of every stage counts."""
    return sum(json.loads(f.read_text())["est_usd"] for f in out.glob(f"runs/{arm}.*/score.json"))


def round_spent(out: Path) -> float:
    """Host runs of every combination: all --out folders of a round share one parent."""
    return sum(json.loads(f.read_text())["est_usd"] for f in out.parent.glob("*/runs/*/score.json"))


def lane(rs: list, out: Path, pkg: Path, ref: dict, cap: float, total: float = float("inf")) -> str:
    """One host's runs in order. Stops on 3 invalid runs in a row or at a cost cap."""
    bad = 0
    for r in rs:
        limit = 8.0 if r["arm"] == "grok-build-gemini" else cap
        for _ in range(2):  # an invalid run gets one retry
            if spent(out, r["arm"]) >= limit:
                return f"stopped at the ${limit:.0f} cap"
            if round_spent(out) >= total:
                return f"stopped: the round reached its ${total:.0f} total"
            s = one(r, out, pkg, ref)
            if s["valid"] or s["attempt"] >= 2:
                break
        bad = 0 if s["valid"] else bad + 1
        if bad >= 3:
            return "stopped: 3 invalid runs in a row"
    return f"done, ${spent(out, rs[0]['arm']):.2f}"


def sign_in_check(out: Path, pkg: Path, arms=()) -> int:
    """One tiny signed-in call per arm through the same protections, before anything else is spent."""
    res = {}
    for arm in arms or HOSTS:
        host, exe, *_ = HOSTS[arm]
        live = LIVE / "live" / secrets.token_hex(6)
        (live / "ws").mkdir(parents=True)
        env = base_env(live, exe)
        r = subprocess.run(argv(arm, "Reply with the single word READY.", live, pkg), cwd=live / "ws", env=env,
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180)
        (live / "stdout.jsonl").write_text(r.stdout)
        s = read_stream(host, live)
        res[arm] = {"ok": r.returncode == 0 and "READY" in s["final"], "model": s["model"],
                    "est_usd": round(s["cost_usd"] or estimate(host, s["usage"]), 4), "note": "" if r.returncode == 0 else TOKENS.sub("[REDACTED-TOKEN]", r.stderr[-300:])}
        shutil.rmtree(live, ignore_errors=True)
    (out / "signin.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    normal = normal_sign_ins(out)
    return 0 if all(res[a]["ok"] for a in arms or MAIN) and all(normal.values()) else 1


def normal_sign_ins(out: Path) -> dict:
    """Do the operator's own sign-ins still work? Outside the sandbox, with no tools, so Claude Code can save a refresh.

    Claude Code cannot write the keychain during a run. This call before and after each stage makes a lost refresh unlikely.
    Grok has no status command that works without its background service, so only its sign-in file is checked."""
    normal = {}
    for exe, cmd in {"claude": ["-p", "Reply with the single word READY.", "--safe-mode", "--strict-mcp-config", "--tools", "",
                                "--no-session-persistence"], "codex": ["login", "status"]}.items():
        normal[exe] = subprocess.run([binary(exe), *cmd], cwd="/", stdin=subprocess.DEVNULL, capture_output=True,
                                     timeout=120).returncode == 0  # exit code only, output dropped
    g = Path.home() / ".grok" / "auth.json"
    normal["grok"] = g.is_file() and g.stat().st_size > 2
    (out / "signin-normal.json").write_text(json.dumps(normal))
    print("the operator's normal sign-ins still work:", normal)
    return normal


def open_files() -> str:
    return subprocess.run(["sysctl", "-n", "kern.num_files"], capture_output=True, text=True).stdout.strip() if sys.platform == "darwin" else ""


def smoke_gate(out: Path) -> dict:
    """{main arm: why its main stage may not start}. Answers may be wrong; the evidence may not."""
    bad: dict = {a: [] for a in MAIN}
    for a in MAIN:
        good_call = False
        for r in [x for x in runs("smoke") if x["arm"] == a]:
            f = out / "runs" / r["id"] / "score.json"
            s = json.loads(f.read_text()) if f.exists() else None
            if not s or not s["valid"] or not s["checks"]["finished"]:
                bad[a].append(f"{r['id']}: {'missing' if not s else s['invalid_why'] or 'did not finish'}")
            good_call |= bool(s) and any(c["exit"] == 0 for c in s["trace"])
        if not good_call:
            bad[a].append(f"{a}: no successful onkc call traced in any smoke run")
    return bad


def cause(out: Path) -> dict:
    """Opening the skill and calling onkc are two things. Both count only in valid runs."""
    rs = [s for f in sorted(out.glob("runs/*/score.json")) if (s := json.loads(f.read_text()))["mode"] == "cause" and ".attempt" not in f.parent.name]
    res: dict = {}
    for t in ("rename", "word-count"):
        good = [s for s in rs if s["task"] == t and s["valid"]]
        res[t] = {"valid": len(good), "opened": sum(s["opened_skill"] for s in good), "called": sum(bool(s["trace"]) for s in good)}
    read = [s["id"] for s in rs if s["valid"] and not s["trace"] and (s["opened_skill"] or s.get("skill_path_only")) or s.get("exit") == -9]
    return res | {"complete": all(x["valid"] == 5 for x in res.values()), "read": read}  # read: runs that a person must check


def park(out: Path) -> None:
    """Move the live folder next to its evidence, where the sandbox lets no run look."""
    if (out / "parked").exists() or not LIVE.exists():
        raise SystemExit(f"nothing to park, or {out / 'parked'} is taken")
    shutil.move(LIVE, out / "parked")


def unpark(out: Path) -> None:
    if (out / "parked").exists():
        if LIVE.exists():
            raise SystemExit(f"{LIVE} belongs to another run set; park that one first")
        shutil.move(out / "parked", LIVE)


def harness() -> dict:
    """Hashes of the requests, checks, judge questions and their evidence, so that nobody can change them after the first run."""
    pack = ROOT / "fixtures" / "changed-rules"
    files = [*HERE.rglob("*.py"), *(f for f in pack.rglob("*") if f.is_file() and f.suffix != ".pyc")]
    return {str(f.relative_to(ROOT)): T.sha(f.read_bytes()) for f in sorted(files)}


def no_steward_list() -> None:
    f = getattr(T, "NOT_HERE", None)
    if f and f.exists():
        raise SystemExit(f"{f} exists: this computer has a steward list, so a run could open the approve window")


def check_set(out: Path) -> None:
    """Stop before the requests, checks or questions of one set touch the evidence of the other."""
    if not (out / "ref.json").exists():
        raise SystemExit(f"{out} holds no runs")
    f = out / "set.json"
    if (json.loads(f.read_text()) if f.exists() else "first") != os.environ.get("ONKC_SET", "first"):
        raise SystemExit(f"{out} belongs to another request set; set ONKC_SET to match")
    no_steward_list()
    f = out / "harness.json"
    if not f.exists() and hasattr(T, "NOT_HERE"):  # the evidence of earlier sets has no such file
        raise SystemExit(f"{out} has no hashes of the requests and checks; use a new --out folder")
    if f.exists() and json.loads(f.read_text()) != harness():
        raise SystemExit("a request, a check or a judge question changed since the first run; use a new --out folder")
    f = out / "round3.json"
    # Evidence of the earlier rounds has no such file: "new" then means the package as it was built.
    if (json.loads(f.read_text()) if f.exists() else ["onkc", "new"]) != CELL:
        raise SystemExit(f"{out} belongs to another path or wording; set ONKC_PATH and ONKC_WORDING to match")


def set_wording(pkg: Path) -> None:
    """Put the chosen description into the installed package, before its hashes are taken."""
    if WORDINGS[CELL[1]]:
        f = pkg / "skills" / "onkc" / "SKILL.md"
        text, n = re.subn(r"(?m)^description: .*$", lambda _: "description: " + WORDINGS[CELL[1]], f.read_text(), count=1)
        if not n:
            raise SystemExit("the skill has no description line")
        f.write_text(text)


def pythons_ok(res: dict, rs=None) -> bool:
    """Did every host and Python of these runs pass its check? Without runs: the bare stage."""
    return all(res.get(f"{r['arm']}.{r['mode']}", {}).get("ok") for r in rs or runs("bare"))


def prepare(out: Path) -> tuple[Path, dict]:
    """Package and shim in LIVE, where a host may read them; reference data in `out`, where it may not."""
    import build
    import install
    pkg = LIVE / "pkg" / f"onkc-{build.version()}"
    if (out / "ref.json").exists():
        check_set(out)
        unpark(out)
    if not (out / "ref.json").exists():
        if LIVE.exists():
            raise SystemExit(f"{LIVE} belongs to another run set; remove it first")
        no_steward_list()
        out.mkdir(parents=True, exist_ok=True)
        (out / "harness.json").write_text(json.dumps(harness()))
        install.install(build.build(out / "dist"), LIVE / "pkg")
        set_wording(pkg)
        shutil.copytree(HERE / "shim", LIVE / "shim", ignore=shutil.ignore_patterns("__pycache__"))
        (out / "set.json").write_text(json.dumps(os.environ.get("ONKC_SET", "first")))
        (out / "round3.json").write_text(json.dumps(CELL))
        (out / "pkg.json").write_text(json.dumps(T.tree(pkg)))
        (out / "ref.json").write_text(json.dumps(T.expected_bundle(pkg, out / "scratch")))
    return pkg, json.loads((out / "ref.json").read_text())


def make_pythons(pkg: Path, modes=OWN_PYTHON["bare"]) -> None:
    """Disposable Pythons: one empty, one with requirements.txt installed, and one empty of a version that the plugin is not tested on."""
    for name in modes:
        py = LIVE / name / "bin" / "python3"
        if name == "untested" and not py.exists():
            new = os.environ.get("ONKC_NEW_PYTHON", "/opt/homebrew/bin/python3")
            if subprocess.run([new, "-c", "import sys; sys.exit(sys.version_info[:2] <= (3, 13))"]).returncode:
                raise SystemExit(f"{new} is not newer than 3.13")
            subprocess.run([new, "-m", "venv", str(LIVE / name)], check=True)
            (LIVE / name / "bin" / "node").symlink_to(shutil.which("node") or "/usr/bin/false")  # Codex starts through node
        if not py.exists():
            subprocess.run([sys.executable, "-m", "venv", str(LIVE / name)], check=True)
        if name == "installed":
            subprocess.run([str(py), "-m", "pip", "install", "-q", "-r", str(pkg / "requirements.txt")], check=True)
        has = subprocess.run([str(py), "-I", "-c", "import yaml, rdflib"], capture_output=True).returncode == 0
        if has != (name == "installed"):
            raise SystemExit(f"the {name} Python {'has' if has else 'lacks'} the plugin's packages")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["plan", "run", "score", "cause", "park"])
    ap.add_argument("--stage", choices=["signin", "smoke", "main", "probe", "regression", "bare", "cause", "new", "install"])
    ap.add_argument("--block", type=int, choices=[1, 2], default=0, help="half of the cause stage")
    ap.add_argument("--arms", default="", help="comma-separated hosts, all if empty")
    ap.add_argument("--total", type=float, default=float("inf"), help="dollars for all --out folders with the same parent")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--cap", type=float, default=28.0, help="API-equivalent dollars per main arm, all stages and attempts")
    a = ap.parse_args()
    if a.cmd == "plan":
        for st in STAGES:
            rs = [r for r in runs(st) if not a.arms or r["arm"] in a.arms.split(",")]
            print(st, len(rs))
            for r in rs:
                print("  ", r["id"])
        return 0
    out = a.out.resolve()
    if a.cmd in ("cause", "park"):
        check_set(out)
        print(json.dumps(cause(out), indent=1) if a.cmd == "cause" else park(out) or "parked")
        return 0
    pkg, ref = prepare(out)
    if a.cmd == "score":
        for f in sorted(out.glob("runs/*/score.json")):
            old = json.loads(f.read_text())
            r = {k: old[k] for k in ("arm", "task", "mode", "rep", "id")}
            save(f, old | score(r, f.parent, ref, old["exit"]))
        return 0
    if not a.stage:
        ap.error("run needs --stage")
    log = {"versions": check_versions(), "open_files_before": open_files()}
    gates = {"preflight.json": True, "signin.json": a.stage != "signin"}
    for name, needed in gates.items():
        got = json.loads((out / name).read_text()) if (out / name).exists() else {}
        if needed and not all(got.get(x, {}).get("ok") for x in ([y for y in a.arms.split(",") if y] or MAIN)):
            print(f"{name} is missing or not clean")
            return 1
    if not all(normal_sign_ins(out).values()):
        print("a normal sign-in does not work; stop and tell the operator")
        return 1
    if a.stage == "signin":
        return sign_in_check(out, pkg, [r["arm"] for r in pick([dict(arm=x) for x in HOSTS], a.arms)] if a.arms else ())
    rs = pick(runs(a.stage, a.block), a.arms)
    if a.stage in OWN_PYTHON:
        make_pythons(pkg, OWN_PYTHON[a.stage])
        f = out / "preflight-python.json"
        if not f.exists() or not pythons_ok(json.loads(f.read_text()), rs):
            print("run preflight.py --pythons first: each host's shell must start the right Python")
            return 1
    if a.stage not in ("smoke", "cause", "install"):  # cause needs no plugin call, install leaves no trace to check
        why = smoke_gate(out)
        print("smoke gate:", json.dumps(why, indent=1))
        rs = [r for r in rs if not why["grok-build" if r["arm"] == "grok-build-gemini" else r["arm"]]]
        if a.stage == "probe" and not all(json.loads((out / g).read_text()).get("grok-build-gemini", {}).get("ok") for g in gates):
            print("the probe arm has no clean preflight or sign-in call")
            return 1
        if not rs:
            return 1
    arms = sorted({r["arm"] for r in rs})
    with ThreadPoolExecutor(len(arms)) as ex:  # one run at a time per host
        for arm, st in zip(arms, ex.map(lambda x: lane([r for r in rs if r["arm"] == x], out, pkg, ref, a.cap, a.total), arms)):
            print(arm, st)
    log["normal_sign_ins_after"] = normal_sign_ins(out)
    (out / f"stage-{a.stage}{a.block or ''}.json").write_text(json.dumps(log | {"open_files_after": open_files()}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
