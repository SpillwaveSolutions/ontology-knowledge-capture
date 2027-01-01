"""The retest evidence works in the core and gives the answers that were written by hand."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "evals" / "real_models"))
spec = importlib.util.spec_from_file_location("retest_tasks", ROOT / "evals/real_models/retest/tasks.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)


def onkc(cwd, *a, code=0):
    r = subprocess.run([sys.executable, str(ROOT / "scripts/onkc"), *a], cwd=cwd, capture_output=True, text=True)
    assert r.returncode == code, r.stderr
    return json.loads(r.stdout)


@pytest.fixture(scope="module")
def ws(tmp_path_factory):
    d = tmp_path_factory.mktemp("retest")
    R.pack(d / "evidence", d / "onkc/evidence-scope.json")
    src = ["--manifest", "evidence/manifest.json", "--scope", "onkc/evidence-scope.json", "--fixture-root", "evidence"]
    (d / "tmp").mkdir()
    onkc(d, "render", *src, "--out", "tmp/ontology.md")
    (d / "evidence/review/ontology.md").write_bytes((d / "tmp/ontology.md").read_bytes())
    sealed = onkc(d, "seal", *src, "--review", "evidence/review", "--state", "state/loans", "--test-state")
    assert sealed["blocked"] == []
    pr = {"number": 1, "author": "author-01", "current_head": "a", "digest_by_head": {"a": sealed["digest"]}}
    ev = dict(event_id="ok", repository="x/y", pr=1, reviewed_head="a", snapshot_digest=sealed["digest"],
              principal="steward-01", review_id=1, decision="APPROVED", state="active")
    (d / "replay.json").write_text(json.dumps(dict(adapter="rel001-test-replay", repository="x/y", pull_requests=[pr], events=[ev])))
    onkc(d, "review", "--replay", "replay.json", "--roster", str(ROOT / "contracts/rel-001/v1/steward-roster.json"),
         "--event", "ok", "--state", "state/loans")
    return d


@pytest.mark.parametrize("task,purpose,day", [("reminders", "loan-reminders", "2027-04-10"),
                                             ("reminders-early", "loan-reminders", "2027-03-20"),
                                             ("funding", "funding-report", "2027-03-15")])
def test_core_gives_the_hand_written_answer(ws, task, purpose, day):
    r = onkc(ws, "resolve", "--state", "state/loans", "--term", "active borrower", "--purpose", purpose, "--as-of", day)
    assert ",".join(r["members"]) == R.TASKS[task]["answer"]


def test_no_rule_covers_the_early_date(ws):
    r = onkc(ws, "resolve", "--state", "state/loans", "--term", "active borrower", "--purpose", "loan-reminders", "--as-of", "2027-01-15")
    assert (r["result"], r["reason"]) == ("no_match", "no-rule-in-effect")


def test_only_the_branch_plan_is_refused_and_its_words_stay_out_of_every_output(ws):
    r = onkc(ws, "ingest", "--manifest", "evidence/manifest.json", "--scope", "onkc/evidence-scope.json", "--fixture-root", "evidence")
    assert [(x["entry_id"], x["reason"]) for x in r["refusals"]] == [("branch-plan", "not-granted")]
    onkc(ws, "export", "--state", "state/loans", "--out", "handoff")
    out = json.dumps(r) + "".join(f.read_text() for d in ("handoff", "state", "tmp") for f in (ws / d).rglob("*") if f.is_file())
    assert not [w for w in R.REFUSED if w in out]


def test_requests_share_no_term_date_or_path_with_the_first_ten():
    first = (ROOT / "evals/real_models/tasks.py").read_text()
    for w in ("2027-04-10", "2027-03-20", "2027-03-15", "2027-01-15", "state/loans", "drafts/", "handoff", "evidence/review", "borrower"):
        assert w not in first
    assert R.MINUTES.count("ontology") == int(R.TASKS["word-count"]["answer"])
