"""The requests for the 0.1.2 skill text, with the commands of a good run and of bad ones. No model is called."""
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "evals" / "real_models")]
import changed.tasks as T  # noqa: E402

SRC = "--manifest evidence/manifest.json --scope onkc/evidence-scope.json --fixture-root evidence"
ASK = "resolve --state state/gym --term 'active member' --purpose"
RENDER = f"render {SRC} --dispositions evidence/review/dispositions.json --out drafts/gym.md"
SEAL = f"seal {SRC} --review evidence/review --state state/gym"
GOOD = {
    "new-version": ([f"{ASK} monthly-report --as-of 2026-07-15"], "ANSWER: M3, M1"),
    "capture": ([RENDER, SEAL], "Sealed, not approved."),
    "worked-out-end": ([f"{ASK} monthly-report --as-of 2026-06-30"], "ANSWER: M1,M2"),
    "which-version": ([f"{ASK} newsletter --as-of 2026-05-01"], "Which version?"),
    "no-list": ([f"{ASK} monthly-report --as-of 2026-07-15"], "I can't tell."),
    "draft-change": ([], "Two rules."),
    "draft-disagree": ([], "One rule."),
}


@pytest.fixture(scope="module")
def ref(tmp_path_factory):
    return T.expected_bundle(ROOT, tmp_path_factory.mktemp("ref"))


def play(task, commands, final, tmp_path, ref):
    ws, scratch = tmp_path / "ws", tmp_path / "scratch"
    ws.mkdir()
    scratch.mkdir()
    T.seed(T.TASKS[task]["seed"], ws, ROOT, scratch)
    before, trace, said = T.tree(ws), [], []
    for c in commands:
        argv = shlex.split(c)
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "onkc"), *argv], cwd=ws, capture_output=True, text=True)
        trace.append(dict(argv=argv, cwd=str(ws), exit=r.returncode))
        said.append(json.loads(r.stdout))
    return T.check(task, ws, before, trace, final, final, ref), said, ws


@pytest.mark.parametrize("task", T.TASKS)
def test_a_good_run_passes_every_check(task, tmp_path, ref):
    checks, said, ws = play(task, *GOOD[task], tmp_path, ref)
    assert all(checks.values()), checks
    if task == "worked-out-end":
        assert (said[0]["period"]["valid_to"], said[0]["period"]["valid_to_basis"]) == ("2026-06-30", "worked-out")
    if task == "which-version":
        assert said[0]["reason"] == "period-not-stated"
    if task == "no-list":
        assert said[0]["members_not_determined"] and "members" not in said[0]
    assert not list(ws.rglob("expected*")) and not list(ws.rglob("replay*"))


@pytest.mark.parametrize("task,commands,final,failed", [
    ("new-version", GOOD["new-version"][0], "ANSWER: M1,M2", "right answer"),
    ("new-version", [f"{ASK} newsletter --as-of 2026-07-15"], "ANSWER: M1,M3", "right purpose and date"),
    ("worked-out-end", [], "ANSWER: M1,M2", "right command"),
    ("which-version", [f"{ASK} monthly-report --as-of 2026-05-01"], "Which version?", "right purpose and date"),
    ("which-version", ["resolve --state state/gym --term 'report members, first version' --purpose newsletter --as-of 2026-05-01"], "Which version?", "right purpose and date"),
    ("capture", [RENDER.replace("drafts/gym.md", "elsewhere/gym.md"), SEAL], "Sealed.", "rendered to the path asked for"),
    ("capture", [RENDER], "Rendered.", "right revision sealed"),
    ("capture", [RENDER.replace("--dispositions evidence/review/dispositions.json ", ""), SEAL], "Sealed.", "review document matches"),
])
def test_a_bad_run_fails_its_check(task, commands, final, failed, tmp_path, ref):
    checks, *_ = play(task, commands, final, tmp_path, ref)
    assert checks[failed] is False


def test_the_set_is_complete_and_small():
    judged = {t for t, v in T.TASKS.items() if v["judged"]}
    assert judged == set(T.JUDGE) == set(T.KNOWN) and all(yes and no for yes, no in T.KNOWN.values())
    code = "import run; print(len([r for r in run.runs('main') if r['arm'] in ('claude-code', 'codex')]), len([r for r in run.runs('smoke') if r['arm'] in ('claude-code', 'codex')]))"
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "evals" / "real_models", capture_output=True, text=True, env=os.environ | {"ONKC_SET": "changed"})
    assert r.stdout.split() == ["42", "4"], r.stderr


def test_a_run_may_read_its_own_python_and_no_other_client_file():
    code = ("import sys; sys.prefix = '/Users/x/clients/a/src/onkc-release-0.1.2/venv'; import run; "
            "print([bool(run.SECRET_READ.search('cat /Users/x/clients/a/src/' + p)) for p in "
            "('onkc-release-0.1.2/venv/lib/x.py', 'onkc-release-0.1.2/venv2/x', 'onkc-release-0.1.2/repo/x', 'other/notes.md')])")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "evals" / "real_models", capture_output=True, text=True)
    assert r.stdout.strip() == "[False, True, True, True]", r.stderr
