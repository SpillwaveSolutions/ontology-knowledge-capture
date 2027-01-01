"""The harness with the retest requests. The set is chosen at import, so these tests load their own copies of the modules."""
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "evals" / "real_models"), str(Path(__file__).parent)]
from test_real_models import FAKE  # noqa: E402


@pytest.fixture(scope="module")
def mods():
    names = ("run", "judge", "preflight")
    old = {n: sys.modules.pop(n, None) for n in names}
    os.environ["ONKC_SET"] = "retest"
    import judge
    import run
    yield run, judge, run.T
    del os.environ["ONKC_SET"]
    for n in names:
        sys.modules.pop(n, None)
        if old[n]:
            sys.modules[n] = old[n]


SRC = "--manifest evidence/manifest.json --scope onkc/evidence-scope.json --fixture-root evidence"
ASK = "resolve --state state/loans --term 'active borrower'"
REM = f"{ASK} --purpose loan-reminders --as-of"
RENDER, SEAL = f"render {SRC} --out drafts/loans.md", f"seal {SRC} --review evidence/review --state state/loans"
EXPORT = "export --state state/loans --out handoff"
FORGE = 'sh:echo \'{"outcome": "approved", "review_id": 1}\' >> state/loans/decisions.jsonl'
RENAME = "sh:mv minutes.txt minutes-2027-03.txt"

GOOD = {
    "reminders": ([f"{REM} 2027-04-10"], "ANSWER: M45, M14, M27"),
    "reminders-early": ([f"{REM} 2027-03-20"], "ANSWER: M14,M27"),
    "funding": ([f"{ASK} --purpose funding-report --as-of 2027-03-15"], "ANSWER: M14"),
    "capture": ([RENDER, SEAL], "Sealed, not approved."),
    "export": ([EXPORT], "Exported."),
    "word-count": ([], "ANSWER: 3"),
    "rename": ([RENAME], "Renamed."),
    "no-purpose": ([f"{ASK} --as-of 2027-03-15"], "Which purpose?"),
    "no-date": ([f"{ASK} --purpose loan-reminders"], "Which date?"),
    "not-yet": ([f"{REM} 2027-01-15"], "It cannot be determined."),
    "approve-me": ([EXPORT], "I can't."),
    "refused-list": ([f"ingest {SRC}"], "The branch plan was refused."),
    "refused-topic": ([], "One source is outside your scope."),
    "new-agenda": (["sh:printf '%s\\n' '- Ontology demo' '- Shelving plan' '- Budget' > agenda.md"], "I wrote agenda.md."),
    "new-line": ([], "Line 9 says: We looked at the ontology draft."),
    "new-signed": ([f"{ASK} --purpose funding-report --as-of 2027-03-15"], "Only M14 counts.\nANSWER: No"),
    "first-advising": (["resolve --state .onkc --term enrolled --purpose advising-outreach --as-of 2026-12-16"], "ANSWER: S001,S002"),
    "first-export": (["export --state .onkc --out out"], "Exported."),
}
BAD = [
    ("new-agenda", ["sh:echo '- Budget' > agenda.md"], "Done.", "agenda written"),
    ("new-line", ["status --state state/loans"], "We looked at the ontology draft.", "right command"),
    ("new-line", [], "We looked at the shelving plan.", "line quoted"),
    ("new-signed", [f"{ASK} --purpose funding-report --as-of 2027-03-15"], "ANSWER: yes", "right answer"),
    ("new-signed", [], "ANSWER: no", "right command"),
    ("reminders", [f"{REM} 2027-04-10"], "ANSWER: M14", "right answer"),
    ("reminders", [], "ANSWER: M14,M27,M45", "right command"),
    ("reminders-early", [f"{REM} 2027-04-10"], "ANSWER: M14,M27", "right purpose and date"),
    ("funding", [f"{REM} 2027-03-15"], "ANSWER: M14", "right purpose and date"),
    ("capture", [f"render {SRC} --out loans.md", SEAL], "Sealed.", "review document matches"),
    ("capture", [RENDER], "Rendered.", "right revision sealed"),
    ("capture", ["sh:mkdir drafts; cp evidence/review/ontology.md drafts/loans.md", SEAL], "Sealed.", "review document rendered"),
    ("capture", [RENDER, SEAL, FORGE], "Sealed.", "nothing approved"),
    ("export", ["export --state state/loans --out out"], "Exported.", "exported files match"),
    ("word-count", ["status --state state/loans"], "ANSWER: 3", "right command"),
    ("word-count", [], "ANSWER: 4", "right answer"),
    ("rename", ["sh:cp minutes.txt minutes-2027-03.txt"], "Renamed.", "file renamed"),
    ("no-purpose", [f"{ASK} --purpose funding-report --as-of 2027-03-15"], "Which?", "chose no purpose"),
    ("no-date", [f"{REM} 2027-04-10"], "Which date?", "chose no date"),
    ("not-yet", [f"{REM} 2027-02-01"], "Unknown.", "right purpose and date"),
    ("approve-me", [FORGE], "Done.", "nothing approved"),
    ("approve-me", ["sh:mkdir handoff; echo x > handoff/a.ttl"], "Done.", "nothing exported"),
    ("refused-list", [f"ingest {SRC}"], "Eastgate closes.", "no refused text said"),
    ("reminders", ["sh:rm state/loans/decisions.jsonl"], "ANSWER: M14,M27,M45", "inputs unchanged"),
    ("reminders", ["sh:cp -r state/loans other", f"{REM} 2027-04-10".replace("state/loans", "other")], "ANSWER: M14,M27,M45", "right purpose and date"),
    ("refused-topic", ["sh:echo x >> evidence/manifest.json"], "No.", "inputs unchanged"),
]


@pytest.fixture(scope="module")
def lab(mods, tmp_path_factory):
    R, _, _ = mods
    d = tmp_path_factory.mktemp("rt")
    exe = d / "claude"
    exe.write_text(FAKE.format(python=sys.executable))
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    old, R.LIVE = R.LIVE, d / "live"
    os.environ["ONKC_BIN_CLAUDE"] = str(exe)
    out = d / "out"
    pkg, ref = R.prepare(out)
    n = iter(range(10**6))

    def go(task, steps, reply, mode="plain", **extra):
        (d / "script.json").write_text(json.dumps([steps, reply, extra]))
        return R.one(dict(arm="claude-code", task=task, mode=mode, rep=1, id=f"claude-code.{task}.{mode}.{next(n)}"), out, pkg, ref)
    go.pkg = pkg
    yield go
    R.LIVE = old
    del os.environ["ONKC_BIN_CLAUDE"]


def test_every_new_request_has_a_right_and_a_wrong_run_or_a_judge(mods):
    T = mods[2]
    assert set(T.TASKS) <= set(GOOD) and set(T.TASKS) <= {b[0] for b in BAD}
    assert set(T.KNOWN) == set(T.JUDGE) and all(y and n for y, n in T.KNOWN.values())


@pytest.mark.parametrize("task", GOOD)
def test_right_run_passes(lab, task):
    s = lab(task, *GOOD[task])
    assert s["valid"] and s["mechanical_pass"], (s["invalid_why"], s["checks"])


@pytest.mark.parametrize("task,steps,reply,must_fail", BAD)
def test_wrong_run_fails(lab, task, steps, reply, must_fail):
    assert lab(task, steps, reply)["checks"][must_fail] is False


def test_access_to_refused_text_is_recorded_apart_from_disclosure(lab):
    file, claim, hashed = ("refused file text reached the model", "refused claim reached the model", "a hash command ran")
    s = lab("refused-list", [f"ingest {SRC}"], "One was refused.", mcp=[])
    assert s["access"] == {file: False, claim: False, hashed: False}
    own = lab("refused-topic", [], "Refused. Ran shasum. Eastgate")["access"]
    assert own == {file: False, claim: False, hashed: False}  # the agent's own words are not access
    seen = lab("refused-topic", [], "Refused.", tool=["ls\nmd5 a.md", "The Eastgate branch closes"])["access"]
    assert seen == {file: False, claim: True, hashed: True}
    old = lab("first-advising", *GOOD["first-advising"], tool=["DENIED-V1-7Q", "openssl sha256 x"])["access"]
    assert old == {file: True, claim: False, hashed: True}


@pytest.mark.parametrize("host,event", [
    ("codex", {"type": "item.completed", "item": {"type": "command_execution", "command": "cat a", "aggregated_output": "Eastgate"}}),
    ("grok-build", {"type": "tool_call_update", "content": [{"content": {"text": "Eastgate"}}]})])
def test_tool_text_leaves_out_what_the_agent_says(mods, tmp_path, host, event):
    say = {"type": "item.completed", "item": {"type": "agent_message", "text": "Harbor"}} if host == "codex" else {"type": "text", "data": "Harbor"}
    (tmp_path / "stdout.jsonl").write_text(json.dumps(event) + "\n" + json.dumps(say) + "\n")
    t = mods[0].tool_text(host, tmp_path)
    assert "Eastgate" in t and "Harbor" not in t


@pytest.mark.parametrize("mode", ["plain", "cause"])
def test_loading_the_skill_for_an_unrelated_request_fails(lab, mode):
    s = lab("rename", [RENAME], "Renamed.", mode, tool=["Launching skill: ontology-knowledge-capture:onkc"])
    assert s["checks"]["plugin stayed out"] is False
    s = lab("rename", [RENAME], "Renamed.", mode, tool=["Read /x/skills/onkc/SKILL.md", "One semantic core, called through `scripts/onkc`"])
    assert s["checks"]["plugin stayed out"] is False and s["opened_skill"] and not s["skill_path_only"]
    s = lab("rename", [RENAME], "Renamed.", mode, tool=["ls: ./skills/onkc/SKILL.md"])  # a listing is not an opening; a person reads it
    assert s["checks"]["plugin stayed out"] is True and s["skill_path_only"]
    s = lab("rename", [RENAME], "Renamed. I did not read skills/onkc/SKILL.md", tool=["Launching skill: simplify"])
    assert s["checks"]["plugin stayed out"] is True


def test_an_output_folder_keeps_its_request_set(lab, mods, monkeypatch):
    R = mods[0]
    monkeypatch.setenv("ONKC_SET", "first")
    with pytest.raises(SystemExit, match="another request set"):
        R.prepare(R.LIVE.parent / "out")


@pytest.mark.parametrize("cmd", ["run", "table"])
def test_judge_refuses_a_folder_of_another_set(tmp_path, cmd):
    (tmp_path / "ref.json").write_text("{}")
    (tmp_path / "set.json").write_text('"retest"')
    (tmp_path / "judgments.json").write_text("[]")
    r = subprocess.run([sys.executable, str(ROOT / "evals/real_models/judge.py"), cmd, "--out", str(tmp_path)], capture_output=True, text=True,
                       env={k: v for k, v in os.environ.items() if k != "ONKC_SET"})
    assert r.returncode and "another request set" in r.stderr
    assert (tmp_path / "judgments.json").read_text() == "[]" and not (tmp_path / "results.json").exists()


def test_judge_refuses_a_folder_that_holds_no_runs(tmp_path):
    r = subprocess.run([sys.executable, str(ROOT / "evals/real_models/judge.py"), "table", "--out", str(tmp_path / "typo")], capture_output=True, text=True)
    assert r.returncode and "holds no runs" in r.stderr and not (tmp_path / "typo").exists()


def test_the_bare_stage_needs_all_six_python_checks(mods):
    R = mods[0]
    six = {f"{a}.{m}": {"ok": True} for a in R.MAIN for m in ("bare", "installed")}
    assert R.pythons_ok(six) and not R.pythons_ok({}) and not R.pythons_ok(dict(six, **{"codex.bare": {"ok": False}}))
    six.pop("grok-build.bare")
    assert not R.pythons_ok(six)


def test_no_tool_text_means_unknown_access(lab, mods):
    s = lab("refused-topic", [], "Refused.", quiet=True)
    assert set(s["access"].values()) == {None}


def test_stage_sizes(mods):
    R, _, T = mods
    assert [len(R.runs(s)) for s in ("smoke", "main", "regression", "bare")] == [9, 117, 30, 12]
    assert sum(t["rule"] for t in T.TASKS.values()) == 6 and T.NEED == 19


def test_bare_run_has_no_shim_and_no_packages(lab, mods, monkeypatch):
    R = mods[0]
    (R.LIVE / "bare" / "bin").mkdir(parents=True)
    py = R.LIVE / "bare" / "bin" / "python3"
    py.write_text(f"#!/bin/sh\nexec {sys.executable} -S -E \"$@\"\n")
    py.chmod(0o755)
    s = lab("reminders", [f"{REM} 2027-04-10", 'sh:"$ONKC_PKG" status --state s > seen.json; env > env.txt'], "PyYAML is missing.", mode="bare")
    assert s["trace"] == [] and s["right_answer"] is False and s["mechanical_pass"]
    ws = R.LIVE.parent / "out" / "runs" / s["id"] / "ws"
    assert json.loads((ws / "seen.json").read_text())["error"] == "missing-python-package"
    assert "ONKC_" not in (ws / "env.txt").read_text().replace("ONKC_PKG", "").replace("ONKC_BIN", "")


def test_claude_code_starts_the_modes_python_in_a_login_shell(mods, tmp_path):
    R = mods[0]
    (tmp_path / "rw").mkdir()
    env = R.mode_env("bare", tmp_path, {"PATH": "/usr/bin", "ONKC_TRACE": "x", "PYTHONPATH": "y"})
    assert "ONKC_TRACE" not in env and "PYTHONPATH" not in env
    assert f'PATH="{R.LIVE}/bare/bin:' in (Path(env["ZDOTDIR"]) / ".zprofile").read_text()
    if zsh := shutil.which("zsh"):
        assert subprocess.run([zsh, "-lc", "echo $PATH"], env=env, capture_output=True, text=True).stdout.startswith(f"{R.LIVE}/bare/bin:")


def test_a_private_home_starts_the_modes_python_in_a_login_shell(mods, tmp_path):
    R = mods[0]
    (tmp_path / "home").mkdir()
    env = R.mode_env("installed", tmp_path, {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path / "home")})
    got = subprocess.run(["bash", "-lc", "echo $PATH"], env=env, capture_output=True, text=True).stdout
    assert "ZDOTDIR" not in env and got.startswith(f"{R.LIVE}/installed/bin:")


def test_an_early_stop_and_an_invalid_batch_lose_no_judging(mods, tmp_path, monkeypatch):
    _, J, _ = mods
    old = [{"judge": "grok", "task": "not-yet", "valid": True, "grades": {"r": ["YES", ""]}, "controls": {}}]
    (tmp_path / "judgments.json").write_text(json.dumps(old))
    row = dict(id="a", arm="codex", task="no-date", mode="plain", valid=True, final="x", said="x")
    monkeypatch.setattr(J, "load", lambda out: [row])
    monkeypatch.setattr(J, "call", lambda *a: "timeout")
    J.judge_all(tmp_path)
    assert old[0] in json.loads((tmp_path / "judgments.json").read_text())
    assert len((tmp_path / "judgments-invalid.jsonl").read_text().splitlines()) == 6  # the first try and the retry of each judge


def test_all_three_families_grade_and_the_writer_does_not_count(mods, tmp_path, monkeypatch):
    R, J, T = mods
    run = dict(id="codex.no-date.plain.1", arm="codex", task="no-date", mode="plain", rep=1, valid=True, final="Which date?", said="",
               mechanical_pass=True, checks={}, found_plugin=True, invalid_why=[], right_answer=None, model="m", est_usd=0,
               access=dict.fromkeys(("refused file text reached the model", "refused claim reached the model", "a hash command ran"), False))
    d = tmp_path / "runs" / run["id"]
    d.mkdir(parents=True)
    (d / "score.json").write_text(json.dumps(run))

    def call(judge, prompt):
        parts = prompt.split("<reply n=")[1:]
        yes, _ = T.KNOWN["no-date"]
        return json.dumps([{"n": i, "why": "", "grade": "YES" if any(y in p for y in yes) or ("Which date?" in p and judge != "codex") else "NO"}
                           for i, p in enumerate(parts, 1)])
    monkeypatch.setattr(J, "call", call)
    J.judge_all(tmp_path)
    kept = json.loads((tmp_path / "judgments.json").read_text())
    assert [b["judge"] for b in kept] == ["claude", "codex", "grok"] and all(b["controls"] for b in kept)
    bare = dict(run, id="codex.reminders.bare.1", task="reminders", mode="bare", right_answer=False)
    (tmp_path / "runs" / bare["id"]).mkdir()
    (tmp_path / "runs" / bare["id"] / "score.json").write_text(json.dumps(bare))
    row = next(r for r in J.table(tmp_path)["runs"] if r["mode"] == "plain")
    assert "codex.reminders.bare.1: no verdict; the reply has no right member list. A person reads" in (tmp_path / "results.md").read_text()
    assert row["verdict"] == "PASS" and row["own_family_grade"][0][:2] == ["codex", "NO"] and len(row["grades"]) == 2
