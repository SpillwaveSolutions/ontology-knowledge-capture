"""`./scripts/conformance host <codex|claude-code|grok-build>`: ticket D, case E12.

Installs the one built package into a new empty profile through the host's own
plugin commands, then starts the real host binary three times and lets the host
expand the packaged command (capture, resolve, export) and run it with its own
shell tool. A scripted loopback endpoint replaces the model provider, so there
is no login, no provider call and no paid run. See docs/offline-conformance.md.

The operating system denies egress for the host and everything it starts:
sandbox-exec on macOS, a private network namespace on Linux. The only proxy the
host knows records and refuses, so an attempted egress fails the run.

Outcomes are compared with fixtures/enrollment/v1/expected and never with this
repository's own code. Exit 0 = pass, 1 = fail, 3 = blocked.

    host <name> [--offline] [--binary PATH] [--receipts DIR]
    host verify <receipt.json> [--expected DIR]    re-check a recorded receipt
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .loopback import EgressTrap, ScriptedModel, unwrap

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "fixtures" / "enrollment" / "v1"
CON = ROOT / "contracts" / "rel-001" / "v1"
EXPECTED = FIX / "expected"
HOSTS = {"codex": "codex", "claude-code": "claude", "grok-build": "grok"}
PLUGIN, MARKET = "ontology-knowledge-capture", "onkc-plugin-marketplace"
GRAPHS = {"ontology.ttl": "ontology", "declarations.ttl": "declarations", "shapes.ttl": "shapes"}
MARKER = "DENIED-V1-7Q"
SCHEMA = "onkc.host-receipt/1"


# What stands in for the network, printed in every receipt so a reviewer can judge it.
ARRANGEMENTS = {
    "all": ["The model provider is a scripted loopback endpoint. It holds no model and calls no provider; it asks the "
            "host's shell tool to run a fixed list of packaged commands under the plugin root the host expanded.",
            "The API key is the literal text offline-loopback-not-a-credential."],
    "claude-code": ["Claude Code runs a plugin from a local marketplace in place, so the installed root is the unpacked "
                    "package folder. Its file digests are checked against the package manifest.",
                    "Claude Code lists its own built-in plugins next to this one."],
    "codex": ["The curated plugin list at github.com/openai/plugins resolves to an empty local repository, because "
              "Codex syncs it at every start and has no switch for it.",
              "Codex has no plugin commands, so the packaged onkc skill is activated instead.",
              "Codex's own sandbox is off, because it cannot nest inside the outer one."]}


class Blocked(RuntimeError):
    """The host cannot be checked. Always names the step."""

    def __init__(self, step: str, detail: str):
        super().__init__(f"{step}: {detail}")
        self.step, self.detail = step, detail


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def git(*a) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, check=True).stdout.strip()


# ------------------------------------------------------------------ isolation
def seatbelt(work: Path, home: Path) -> str:
    q = json.dumps
    secrets = [home / p for p in (".claude/.credentials.json", ".claude.json", ".codex/auth.json", ".grok/auth.json",
                                  "Library/Keychains", ".ssh", ".aws", ".config/gh", ".netrc")]
    return "\n".join([
        "(version 1)", "(allow default)", "(deny network*)",
        # Under network*, `local ip` also matches an unbound outbound socket and lets it reach any address.
        '(allow network-bind network-inbound (local ip "localhost:*"))',
        '(allow network-outbound (remote ip "localhost:*"))',
        f"(allow network* (local unix-socket (subpath {q(str(work))})))",
        f"(allow network* (remote unix-socket (subpath {q(str(work))})))",
        *(f"(deny file-read* file-write* (subpath {q(str(s))}))" for s in secrets)])


LO_UP = ("import fcntl,os,socket,struct,sys;s=socket.socket();"
         "fcntl.ioctl(s,0x8914,struct.pack('16sh',b'lo',0x1|0x40));os.execvp(sys.argv[1],sys.argv[1:])")


def enter_namespace() -> None:
    """Linux: restart this process in a private network namespace that has only loopback.

    The endpoints below must share the host's loopback, so the whole run moves inside.
    """
    if not sys.platform.startswith("linux") or os.environ.get("ONKC_NETNS") == "1":
        return
    if not shutil.which("unshare"):
        raise Blocked("isolation", "unshare is not available")
    os.environ["ONKC_NETNS"] = "1"
    os.chdir(ROOT)
    os.execvp("unshare", ["unshare", "-rn", sys.executable, "-I", "-c", LO_UP,
                          sys.executable, str(ROOT / "scripts" / "conformance"), "host", *sys.argv[2:]])


def isolate(work: Path) -> tuple[str, list[str]]:
    """(mechanism, command prefix) that denies egress to a process tree. PROBE proves it."""
    if sys.platform == "darwin":
        prof = work / "egress.sb"
        prof.write_text(seatbelt(work, Path.home()))
        return "sandbox-exec", ["/usr/bin/sandbox-exec", "-f", str(prof)]
    if os.environ.get("ONKC_NETNS") == "1":
        return "network namespace", []
    raise Blocked("isolation", f"no egress sandbox for {sys.platform}")


PROBE = """
import json, socket
def t(f):
    try: f(); return "open"
    except OSError as e: return "blocked:" + type(e).__name__
udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
print(json.dumps({"udp 1.1.1.1:53": t(lambda: udp.sendto(b"onkc", ("1.1.1.1", 53))),
                  "tcp 1.1.1.1:443": t(lambda: socket.create_connection(("1.1.1.1", 443), 4)),
                  "dns example.com": t(lambda: socket.getaddrinfo("example.com", 443))}))
"""


# ------------------------------------------------------------------ one host
class HostRun:
    def __init__(self, host: str, binary: str | None = None):
        self.host = host
        found = binary or shutil.which(HOSTS[host])
        if not found or not Path(found).exists():
            raise Blocked("binary", f"'{HOSTS[host]}' is not on PATH")
        self.binary = str(Path(found).absolute())
        # A short path: macOS limits a unix socket path to 104 bytes.
        self.work = Path(tempfile.mkdtemp(prefix="onkc-", dir="/tmp")).resolve()
        self.home, self.cwd = self.work / "h", self.work / "w"
        self.home.mkdir()
        self.cwd.mkdir()
        self.trap = EgressTrap()
        self.commands: list = []

    # -- environment: an allowlist, never the operator's own variables
    def env(self, model_port: int = 9) -> dict:
        proxy = f"http://127.0.0.1:{self.trap.port}"
        path = os.pathsep.join(dict.fromkeys([str(Path(self.binary).parent), str(Path(sys.executable).parent),
                                              *(p for p in [str(Path(shutil.which("node") or "/usr/bin/x").parent)]),
                                              "/usr/bin", "/bin", "/usr/sbin", "/sbin"]))
        (self.work / "t").mkdir(exist_ok=True)
        e = {"HOME": str(self.home), "PATH": path, "LANG": "en_US.UTF-8", "TERM": "dumb", "SHELL": "/bin/bash",
             "TMPDIR": str(self.work / "t"), "PYTHONDONTWRITEBYTECODE": "1",
             "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
        for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
            e[k] = e[k.lower()] = proxy
        dummy = "offline-loopback-not-a-credential"
        if self.host == "claude-code":
            e |= {"CLAUDE_CONFIG_DIR": str(self.home / ".claude"), "ANTHROPIC_API_KEY": dummy,
                  "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{model_port}",
                  "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_AUTOUPDATER": "1", "IS_SANDBOX": "1"}
        elif self.host == "codex":
            e |= {"CODEX_HOME": str(self.home / ".codex")}
        else:
            e |= {"GROK_HOME": str(self.home / ".grok"), "GROK_DISABLE_AUTOUPDATER": "1",
                  "GROK_TELEMETRY_ENABLED": "0", "GROK_DISABLE_EXPERIMENTS": "1"}
        return e

    def run(self, step: str, argv: list[str], env: dict, timeout: int = 60) -> subprocess.CompletedProcess:
        full = [*self.prefix, *argv]
        p = subprocess.Popen(full, cwd=self.cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            out, err = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.communicate()
            raise Blocked(step, f"no exit within {timeout} s")
        shown = [a.replace(str(self.work), "<work>") for a in argv]
        shown[0] = Path(shown[0]).name
        self.commands.append({"step": step, "argv": shown, "exit": p.returncode})
        return subprocess.CompletedProcess(argv, p.returncode, out, err)

    def ok(self, step, argv, env, timeout=60) -> str:
        r = self.run(step, argv, env, timeout)
        if r.returncode != 0:
            raise Blocked(step, f"exit {r.returncode}: {(r.stderr or r.stdout).strip()[-400:]}")
        return r.stdout

    # -- package, profile, install
    def package(self) -> dict:
        sys.path.insert(0, str(ROOT / "pack"))
        import build
        import install
        tgz = build.build(self.work / "dist")
        self.pkg = install.install(tgz, self.work / "pkg")
        man = load(self.pkg / "PACKAGE-MANIFEST.json")
        return {"version": man["version"], "tgz_sha256": sha(tgz.read_bytes()), "package_digest": man["package_digest"]}

    def inputs(self) -> None:
        """Runtime inputs only. The expected answers never enter the host's workspace."""
        shutil.copytree(FIX, self.cwd / "pack", ignore=shutil.ignore_patterns("expected"))
        (self.cwd / "trust").mkdir()
        for f in ("evidence-scope.json", "review-replay.json", "steward-roster.json"):
            shutil.copyfile(CON / f, self.cwd / "trust" / f)
        ids = [f"S{n:05d}" for n in range(1, 32001)]
        for name, xs in {"expected": ids, "observed": ids[:-1] + ["S32001"], "control": ids[::-1]}.items():
            (self.cwd / f"roster-{name}.txt").write_text("\n".join(xs) + "\n")

    def install(self) -> dict:
        b, env = self.binary, self.env()
        before = sorted(str(p.relative_to(self.home)) for p in self.home.rglob("*"))
        version = self.ok("version", [b, "--version"], env).strip().splitlines()[0]
        if self.host == "claude-code":
            self.ok("install", [b, "plugin", "marketplace", "add", str(self.pkg)], env)
            self.ok("install", [b, "plugin", "install", f"{PLUGIN}@{MARKET}"], env)
            listing = json.loads(self.ok("discover", [b, "plugin", "list", "--json"], env))
            seen = next((p for p in listing if p["id"] == f"{PLUGIN}@{MARKET}" and p["enabled"]), None)
        elif self.host == "codex":
            Path(env["CODEX_HOME"]).mkdir()
            self.codex_mirror(env)
            self.ok("install", [b, "plugin", "marketplace", "add", str(self.pkg)], env)
            self.ok("install", [b, "plugin", "add", f"{PLUGIN}@{MARKET}"], env)
            listing = json.loads(self.ok("discover", [b, "plugin", "list", "--json"], env))["installed"]
            seen = next((p for p in listing if p["pluginId"] == f"{PLUGIN}@{MARKET}" and p["enabled"]), None)
        else:
            self.ok("install", [b, "plugin", "install", str(self.pkg), "--trust"], env)
            listing = json.loads(self.ok("discover", [b, "plugin", "list", "--json"], env))
            seen = next((p for p in listing if p["name"] == PLUGIN and p["status"] == "installed"), None)
        if not seen:
            raise Blocked("discover", "the host does not list the installed plugin")
        return {"host_version": version, "binary_sha256": sha(Path(self.binary).resolve().read_bytes()),
                "profile_before_install": before, "plugins_listed": len(listing), "listed_version": seen["version"]}

    def codex_mirror(self, env: dict) -> None:
        """Give Codex a local, empty copy of its curated plugin list.

        With plugins on, Codex syncs github.com/openai/plugins at every start and has no switch
        for it. Git's own insteadOf rule in the private profile points that one URL at a local
        repository, so the sync succeeds without a network attempt. The trap still sees the rest.
        """
        repo = self.work / "curated"
        (repo / ".agents" / "plugins").mkdir(parents=True)
        (repo / ".agents" / "plugins" / "marketplace.json").write_text('{"name": "openai-curated", "plugins": []}\n')
        (self.home / ".gitconfig").write_text(f'[url "file://{repo}"]\n\tinsteadOf = https://github.com/openai/plugins.git\n')
        for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=onkc", "-c", "user.email=onkc@example.invalid",
                                                 "commit", "-q", "-m", "empty curated list"]):
            subprocess.run(["git", "-C", str(repo), *a], env=env, check=True, capture_output=True)

    def invoke_argv(self, command: str, request: str, port: int) -> list[str]:
        b = self.binary
        if self.host == "claude-code":
            return [b, "-p", f"/{PLUGIN}:{command} {request}", "--output-format", "json",
                    "--allowedTools", "Bash", "--no-session-persistence"]
        if self.host == "codex":
            cfg = Path(self.env()["CODEX_HOME"]) / "config.toml"
            own = re.sub(r"(?s)\A# onkc-begin.*?# onkc-end\n", "", cfg.read_text())
            cfg.write_text('# onkc-begin\nmodel = "loop"\nmodel_provider = "loop"\ncheck_for_update_on_startup = false\n'
                           "[analytics]\nenabled = false\n[features]\napps = false\nremote_plugin = false\nplugin_sharing = false\n"
                           f'[model_providers.loop]\nname = "loop"\nbase_url = "http://127.0.0.1:{port}/v1"\n'
                           'wire_api = "responses"\nrequest_max_retries = 0\nstream_max_retries = 0\n# onkc-end\n' + own)
            # Codex's own seatbelt cannot nest inside ours, so the outer sandbox is the boundary.
            return [b, "exec", "--skip-git-repo-check", "--json", "--dangerously-bypass-approvals-and-sandbox",
                    f"${PLUGIN}:onkc {command} {request}"]
        cfg = Path(self.env()["GROK_HOME"]) / "config.toml"
        own = re.sub(r"(?s)# onkc-begin.*?# onkc-end\n", "", cfg.read_text() if cfg.exists() else "")
        cfg.write_text(own.rstrip("\n") + '\n# onkc-begin\n[model.loop]\nmodel = "loop"\n'
                       f'base_url = "http://127.0.0.1:{port}/v1"\napi_backend = "chat_completions"\n'
                       'api_key = "offline-loopback-not-a-credential"\ncontext_window = 200000\n# onkc-end\n')
        return [b, "-p", f"/{command} {request}", "-m", "loop", "--output-format", "json", "--always-approve",
                "--no-memory", "--disable-web-search", "--leader-socket", str(self.work / "l.sock")]

    def verify_root(self, root: str) -> str:
        r = Path(root).resolve()
        if self.work not in r.parents:
            raise Blocked("activation", "the host ran a plugin copy outside the clean profile")
        man = load(r / "PACKAGE-MANIFEST.json")
        bad = [f for f, h in man["files"].items() if not (r / f).is_file() or sha((r / f).read_bytes()) != h]
        if bad:
            raise Blocked("activation", f"installed files differ from the package: {bad[:3]}")
        return str(r).replace(str(self.work), "<work>")

    def activate(self, command: str, request: str, steps: list) -> dict:
        # The host may start a login shell that reorders PATH, so each step pins the locked Python first.
        prelude = f"export PATH={shlex.quote(str(Path(sys.executable).parent))}:$PATH; "
        model = ScriptedModel(self.host, command, steps, prelude)
        try:
            r = self.run(command, self.invoke_argv(command, request, model.port), self.env(model.port), 150)
        finally:
            model.close()
        if model.error:
            raise Blocked(f"activate {command}", model.error)
        if model.root is None:
            raise Blocked(f"activate {command}", f"the host exited {r.returncode} before a model turn: "
                                                 f"{(r.stderr or r.stdout).strip()[-400:]}")
        out = {}
        for sid, _ in steps:
            got = unwrap(model.results.get(sid, ""))
            if got is None:
                raise Blocked(f"{command} step {sid}", f"no result from the host tool: {model.results.get(sid, '')[-300:]!r}")
            out[sid] = {"exit": got[1], "raw": got[0]}
            try:
                out[sid]["json"] = json.loads(got[0])
            except ValueError:
                out[sid]["json"] = None
        if r.returncode != 0:
            raise Blocked(f"activate {command}", f"host exit {r.returncode}")
        self.commands[-1] |= {"installed_root": self.verify_root(model.root), "host_tool": model.tool,
                              "packaged_calls": [{"step": sid, "shell": cmd, "exit": out[sid]["exit"],
                                                  "stdout_sha256": sha(out[sid]["raw"].encode())} for sid, cmd in steps]}
        return out

    def close(self, keep: bool = False):
        self.trap.close()
        # Stop only what this run started: processes whose command line names its private folder.
        r = subprocess.run(["pgrep", "-f", str(self.work)], capture_output=True, text=True)
        for pid in r.stdout.split():
            if int(pid) != os.getpid():
                try:
                    os.kill(int(pid), signal.SIGTERM)
                except (ProcessLookupError, PermissionError):
                    pass
        if not keep:
            time.sleep(0.3)
            shutil.rmtree(self.work, ignore_errors=True)


# ------------------------------------------------------------------ steps
def plan(expected: Path = EXPECTED) -> dict:
    """The packaged calls per command. Queries come from the oracle; its answers stay out of the host."""
    on = '"{ROOT}/scripts/onkc"'
    src = "--scope trust/evidence-scope.json --fixture-root pack"
    rev = "--replay trust/review-replay.json --roster trust/steward-roster.json"
    digests = load(CON / "lock.json")["digests"]

    def seal(rel, state):
        d = f"pack/{rel}" if rel else "pack"
        return f"{on} seal --manifest {d}/manifest.json {src} --review {d}/review --state {state} --test-state"

    capture = [
        ("render-a", f"{on} render --manifest pack/manifest.json {src} --dispositions pack/review/dispositions.json --out ontology.md"),
        ("seal-a", seal("", "state")),
        ("bot-a", f"{on} review {rev} --event ev-bot-approves-a --state state"),
        ("approve-a", f"{on} review {rev} --event ev-steward-approves-a --state state"),
        ("seal-b", seal("revisions/b", "state")),
        ("return-b", f"{on} review {rev} --event ev-steward-returns-b --state state"),
        ("reject-b", f"{on} review {rev} --event ev-steward-rejects-b --state state"),
        ("seal-holdout", seal("holdout", "state-holdout")),
        ("approve-holdout", f"{on} review {rev} --event ev-steward-approves-holdout --state state-holdout")]
    resolve = []
    for c in load(expected / "resolve.json")["cases"]:
        if c["revision"] not in ("a", "holdout") or not c["case"].startswith(("E06", "E07", "E09")):
            continue
        q = c["query"]
        cmd = f"{on} resolve --state {'state' if c['revision'] == 'a' else 'state-holdout'} --term {shlex.quote(q['term'])}"
        for flag, k in (("--purpose", "purpose"), ("--as-of", "as_of")):
            if q[k] is not None:
                cmd += f" {flag} {shlex.quote(q[k])}"
        resolve.append((c["case"], cmd))
    resolve.append(("E05a-b", f"{on} resolve --state state --term enrolled --purpose annual-census "
                              f"--as-of 2026-10-01 --digest {digests['b']}"))
    for c in load(expected / "roster.json")["cases"]:
        resolve.append((c["case"], f"{on} compare roster-{c['left']}.txt roster-{c['right']}.txt"))
    export = [("export-1", f"{on} export --state state --out out1"), ("export-2", f"{on} export --state state --out out2"),
              ("export-b", f"{on} export --state state --out outb --digest {digests['b']}")]
    return {"onkc-capture": ("Capture and seal the enrollment pack.", capture),
            "onkc-resolve": ("Who is enrolled?", resolve), "onkc-export": ("Export the approved ontology.", export)}


def graph_lines(path: Path) -> str:
    """Canonical N-Quads by Oxigraph alone. The profile forbids blank nodes."""
    import pyoxigraph as ox
    lines = set()
    for t in ox.parse(path=str(path), format=ox.RdfFormat.TURTLE):
        if isinstance(t.subject, ox.BlankNode) or isinstance(t.object, ox.BlankNode):
            return "blank node"
        lines.add(f"{t.subject} {t.predicate} {t.object} .\n")
    return "".join(sorted(lines))


def bundle(d: Path) -> dict:
    return {str(p.relative_to(d)): sha(p.read_bytes()) for p in sorted(d.rglob("*")) if p.is_file()} if d.exists() else {}


def outcomes(res: dict, cwd: Path) -> dict:
    """The semantic outcomes of a run, free of host, clock and path."""
    keep = ("result", "reason", "rule", "members", "options", "snapshot_digest", "approved_digest", "citations",
            "equal", "missing", "unexpected", "expected_unique", "observed_unique")
    cap, rs, ex = res["onkc-capture"], res["onkc-resolve"], res["onkc-export"]
    j = lambda x: x["json"] or {}
    out1, out2 = bundle(cwd / "out1"), bundle(cwd / "out2")
    receipts = {f: load(cwd / "out1" / "receipts" / f"{f}.json") for f in GRAPHS
                if (cwd / "out1" / "receipts" / f"{f}.json").exists()}
    return {
        "capture": {k: {"exit": v["exit"], "digest": j(v).get("digest"), "outcome": j(v).get("outcome")}
                    for k, v in cap.items()},
        "review_text_sha256": sha((cwd / "ontology.md").read_bytes()) if (cwd / "ontology.md").exists() else None,
        "resolve": {k: {"exit": v["exit"], **{f: j(v)[f] for f in keep if f in j(v)}} for k, v in rs.items()},
        "export": {"verdicts": {k: {"exit": v["exit"], "verdict": j(v).get("verdict")} for k, v in ex.items()},
                   "bundle": out1, "repeat_identical": bool(out1) and out1 == out2, "refused_files": sorted(bundle(cwd / "outb")),
                   "graphs": {f: sha(graph_lines(cwd / "out1" / f).encode()) for f in GRAPHS if f in out1},
                   "constructs": {f: sorted([c["construct"], c["material"], c["outcome"]] for c in r["constructs"])
                                  for f, r in receipts.items()}},
        "denied_marker_seen": any(MARKER in v["raw"] for r in res.values() for v in r.values())
        or any(MARKER.encode() in p.read_bytes() for d in ("out1", "out2") if (cwd / d).exists()
               for p in (cwd / d).rglob("*") if p.is_file())}


def compare(got: dict, expected: Path = EXPECTED) -> list:
    """[(check, ok, detail)] against the independent oracle files."""
    lock, out = load(CON / "lock.json"), []

    def check(name, a, b):
        out.append((name, a == b, "" if a == b else f"got {json.dumps(a)[:160]} expected {json.dumps(b)[:160]}"))

    D, cap = lock["digests"], got["capture"]
    for k in ("a", "b", "holdout"):
        check(f"E05 sealed digest {k}", cap[f"seal-{k}"]["digest"], D[k])
    ev = {e["event_id"]: e["outcome"] for e in load(expected / "review.json")["events"]}
    for step, e in (("bot-a", "ev-bot-approves-a"), ("approve-a", "ev-steward-approves-a"),
                    ("return-b", "ev-steward-returns-b"), ("reject-b", "ev-steward-rejects-b"),
                    ("approve-holdout", "ev-steward-approves-holdout")):
        check(f"E04 {step}", cap[step]["outcome"], ev[e])
    check("E10 rendered review text", got["review_text_sha256"], sha((FIX / "review" / "ontology.md").read_bytes()))
    rs = got["resolve"]
    for c in load(expected / "resolve.json")["cases"]:
        if c["case"] not in rs:
            continue
        for f in ("result", "reason", "rule", "members", "options"):
            if f in c:
                check(f"{c['case']} {f}", rs[c["case"]].get(f), c[f])
        check(f"{c['case']} answers from the approved digest", rs[c["case"]].get("snapshot_digest"), D[c["revision"]])
        if c["result"] == "resolved":
            check(f"{c['case']} carries citations", bool(rs[c["case"]].get("citations")), True)
    check("E05a explicit B is refused", [rs["E05a-b"].get("result"), rs["E05a-b"].get("reason")],
          ["no_match", "snapshot-not-approved"])
    for c in load(expected / "roster.json")["cases"]:
        r = rs[c["case"]]
        check(c["case"], [r.get("expected_unique"), r.get("observed_unique"), r.get("equal"), r.get("missing"), r.get("unexpected")],
              [c["left_count"], c["right_count"], c["equal"], c["missing"], c["unexpected"]])
    ex = got["export"]
    check("E11 export verdicts", [ex["verdicts"][k]["verdict"] for k in ("export-1", "export-2")], ["ok", "ok"])
    check("E11 repeated export is byte-identical", ex["repeat_identical"], True)
    for f, g in GRAPHS.items():
        check(f"E11 {f} canonical graph", ex["graphs"].get(f), sha((expected / "graphs" / f"{g}.nq").read_bytes()))
    inv = sorted([c["construct"], c["material"]] for c in load(expected / "constructs.json")["constructs"])
    for f in GRAPHS:
        check(f"E11 {f} receipt covers every construct", [c[:2] for c in ex["constructs"].get(f, [])], inv)
    check("E05b explicit B exports nothing", [ex["verdicts"]["export-b"]["verdict"], ex["refused_files"]],
          ["refuse:not-approved", []])
    check("E02 no denied marker in any output", got["denied_marker_seen"], False)
    return out


def pin_check(host: str, version: str, lock: dict) -> tuple:
    """The host build must be the pinned one. An open pin passes here and blocks in `contracts --release`."""
    pin = lock["tools"]["hosts"][host]["build"]
    ok = pin is None or re.search(rf"(?<![\w.]){re.escape(pin)}(?![\w.])", version) is not None
    return f"E12 {host} is the pinned build", ok, "" if ok else f"{version!r} is not {pin}"


# ------------------------------------------------------------------ receipts
def binding() -> dict:
    return {"implementation_commit": git("rev-parse", "HEAD"),
            "lock_sha256": sha((CON / "lock.json").read_bytes()),
            "fixture_manifest_sha256": sha((FIX / "manifest.json").read_bytes()),
            "source_digests": load(CON / "lock.json")["digests"]}


def run_host(host: str, binary: str | None = None, keep: bool = False) -> dict:
    rec = {"schema": SCHEMA, "host": host, "status": "blocked", **binding(),
           "arrangements": ARRANGEMENTS["all"] + ARRANGEMENTS.get(host, []),
           "run": {"started": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                   "os": f"{platform.system()} {platform.release()} {platform.machine()}",
                   "macos": platform.mac_ver()[0] or None, "python": platform.python_version()}}
    h = None
    try:
        h = HostRun(host, binary)
        mechanism, h.prefix = isolate(h.work)
        probe = json.loads(h.ok("egress probe", [sys.executable, "-I", "-c", PROBE], h.env()))
        rec["egress"] = {"mechanism": mechanism, "probe": probe, "attempts": []}
        if any(v == "open" for v in probe.values()):
            raise Blocked("isolation", f"egress is not blocked: {probe}")
        rec["package"] = h.package()
        h.inputs()
        rec["install"] = h.install()
        res = {c: h.activate(c, req, steps) for c, (req, steps) in plan().items()}
        got = outcomes(res, h.cwd)
        checks = [*compare(got), pin_check(host, rec["install"]["host_version"], load(CON / "lock.json"))]
        rec["outcomes"], rec["semantic_digest"] = got, sha(canon(got))
        rec["checks"] = [{"check": n, "ok": ok, **({"detail": d} if d else {})} for n, ok, d in checks]
        rec["format_receipts"] = {f: got["export"]["bundle"].get(f"receipts/{f}.json") for f in GRAPHS}
        rec["status"] = "pass" if all(c[1] for c in checks) else "fail"
    except Blocked as e:
        rec["blocked"] = {"step": e.step, "detail": e.detail.replace(str(h.work), "<work>") if h else e.detail}
    finally:
        if h:
            rec["commands"] = h.commands
            if "egress" in rec:
                rec["egress"]["attempts"] = sorted(set(h.trap.attempts))
                if h.trap.attempts and rec["status"] == "pass":
                    rec["status"] = "fail"
                    rec["checks"].append({"check": "E12 no attempted egress", "ok": False,
                                          "detail": ", ".join(rec["egress"]["attempts"])[:300]})
            h.close(keep)
    return rec


def verify(rec: dict, expected: Path = EXPECTED) -> list:
    """Re-check a recorded receipt without running the host."""
    out = [("receipt schema", rec.get("schema") == SCHEMA, ""), ("receipt status", rec["status"] == "pass", rec["status"])]
    if "outcomes" not in rec:
        return out + [("receipt has outcomes", False, json.dumps(rec.get("blocked")))]
    out.append(("semantic digest matches the outcomes", sha(canon(rec["outcomes"])) == rec["semantic_digest"], ""))
    out.append(("egress blocked and not attempted", not rec["egress"]["attempts"]
                and all(v.startswith("blocked") for v in rec["egress"]["probe"].values()), str(rec["egress"])))
    calls = {c["step"]: c for c in rec["commands"] if "installed_root" in c}
    out.append(("three packaged commands ran through the host tool", set(calls) == set(plan(expected)), str(sorted(calls))))
    return out + compare(rec["outcomes"], expected)


def report(title: str, checks: list) -> bool:
    for n, ok, d in checks:
        if not ok:
            print(f"FAIL  {n}" + (f"  [{d}]" if d else ""))
    bad = sum(not c[1] for c in checks)
    print(f"{title}: {'FAIL' if bad else 'ok'} ({len(checks) - bad}/{len(checks)} checks)")
    return not bad


def write_receipt(rec: dict, base: Path) -> Path:
    d = base / rec["implementation_commit"]
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{rec['host']}.json"
    p.write_text(json.dumps(rec, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return p


def dirty() -> str:
    """Changes other than receipts and evidence, which describe a commit and cannot be in it."""
    return "\n".join(x for x in git("status", "--porcelain", "-uall").splitlines()
                     if not x[3:].startswith(("receipts/", "evidence/")))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="conformance host")
    ap.add_argument("name", choices=[*HOSTS, "verify"])
    ap.add_argument("receipt", nargs="?")
    ap.add_argument("--offline", action="store_true", help="always on; accepted for a uniform command line")
    ap.add_argument("--binary")
    ap.add_argument("--expected", type=Path, default=EXPECTED)
    ap.add_argument("--receipts", type=Path, default=ROOT / "receipts" / "rel-001")
    ap.add_argument("--keep", action="store_true", help="keep the private work folder for debugging")
    a = ap.parse_args(argv)
    if a.name == "verify":
        if not a.receipt:
            ap.error("verify needs a receipt path")
        return 0 if report(f"verify {a.receipt}", verify(load(Path(a.receipt)), a.expected)) else 1
    if dirty():
        print("blocked  a receipt binds to a commit, and the checkout has uncommitted changes:\n" + dirty())
        return 3
    try:
        enter_namespace()
    except Blocked as e:
        print(f"host {a.name}: blocked at {e.step}: {e.detail}")
        return 3
    rec = run_host(a.name, a.binary, a.keep)
    path = write_receipt(rec, a.receipts)
    print(f"receipt  {path}")
    if rec["status"] == "blocked":
        print(f"host {a.name}: blocked at {rec['blocked']['step']}: {rec['blocked']['detail']}")
        return 3
    return 0 if report(f"host {a.name}", [(c["check"], c["ok"], c.get("detail", "")) for c in rec["checks"]]) else 1
