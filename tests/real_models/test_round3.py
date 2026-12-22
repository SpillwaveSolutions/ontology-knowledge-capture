"""The stage and switches that ROUND3.md needs."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "evals" / "real_models"


def ask(code: str, **env) -> str:
    """Run in a fresh Python: the request set and the switches are read at import."""
    e = {k: v for k, v in os.environ.items() if not k.startswith("ONKC_")} | {"ONKC_SET": "retest"} | env
    r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(HERE)!r}); import run as R, json\n{code}"],
                       capture_output=True, text=True, env=e)
    return r.stdout.strip() or r.stderr.strip().splitlines()[-1]


def test_cause_stage_is_ten_grok_runs_of_the_two_unrelated_requests():
    rs = json.loads(ask("print(json.dumps(R.runs('cause')))"))
    assert len(rs) == len({r["id"] for r in rs}) == 10
    assert {(r["arm"], r["task"]) for r in rs} == {("grok-build", "rename"), ("grok-build", "word-count")}
    assert not {r["id"] for r in rs} & set(json.loads(ask("print(json.dumps([r['id'] for r in R.runs('main')]))")))


def test_neutral_workspace_has_no_plugin_name_in_its_path():
    assert "onkc" in ask("print(R.LIVE)")
    assert "onkc" not in ask("print(R.LIVE)", ONKC_PATH="neutral")
    assert "ONKC_PATH" in ask("print(R.LIVE)", ONKC_PATH="nuetral")


def test_old_wording_changes_only_the_description(tmp_path):
    code = """
from pathlib import Path
f = Path({0!r}) / 'skills/onkc/SKILL.md'; f.parent.mkdir(parents=True); f.write_text((R.HERE.parents[1] / 'skills/onkc/SKILL.md').read_text())
R.set_wording(Path({0!r}))
print(f.read_text())"""
    new = (ROOT / "skills/onkc/SKILL.md").read_text().strip()
    assert ask(code.format(str(tmp_path / "a"))) == new
    old = ask(code.format(str(tmp_path / "b")), ONKC_WORDING="old")
    changed = [(a, b) for a, b in zip(new.splitlines(), old.splitlines(), strict=True) if a != b]
    assert len(changed) == 1 and all(x.startswith("description: ") for x in changed[0])
    assert "Use it to check an evidence pack" in changed[0][1]


def test_evidence_folder_belongs_to_one_path_and_wording(tmp_path):
    (tmp_path / "ref.json").write_text("{}")
    (tmp_path / "set.json").write_text('"retest"')
    (tmp_path / "round3.json").write_text(json.dumps(["neutral", "old"]))
    code = f"from pathlib import Path; R.check_set(Path({str(tmp_path)!r})); print('ok')"
    assert ask(code, ONKC_PATH="neutral", ONKC_WORDING="old") == "ok"
    assert "belongs to" in ask(code, ONKC_PATH="neutral")
    (tmp_path / "round3.json").unlink()  # evidence of the earlier rounds
    assert ask(code) == "ok"
    assert "belongs to" in ask(code, ONKC_WORDING="old")



def test_blocks_split_the_cause_runs_and_balance_the_two_requests():
    a, b = (json.loads(ask(f"print(json.dumps(R.runs('cause', {n})))")) for n in (1, 2))
    assert len(a) == len(b) == 5 and not {r["id"] for r in a} & {r["id"] for r in b}
    assert {abs(sum(r["task"] == "rename" for r in x) * 2 - 5) for x in (a, b)} == {1}


def test_bare_runs_three_times_and_new_requests_carry_no_verdict():
    bare = json.loads(ask("print(json.dumps(R.runs('bare')))"))
    assert [sum(r["mode"] == m for r in bare) for m in ("bare", "installed")] == [9, 3]
    new = json.loads(ask("print(json.dumps(R.runs('new')))"))
    assert len(new) == 9 and {r["task"] for r in new} == {"new-agenda", "new-line", "new-signed"}
    assert not {"new-agenda", "new-line"} & {r["task"] for r in json.loads(ask("print(json.dumps(R.runs('regression')))"))}
    assert "new-line" not in ask("print([*R.T.TASKS])")


def _score(d, rid, valid=True, opened=False, called=False, usd=1.0):
    f = d / "runs" / rid / "score.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps(dict(id=rid, mode="cause", task=rid.split(".")[1], valid=valid, opened_skill=opened, trace=[1] if called else [], est_usd=usd)))


def test_cause_counts_openings_and_calls_apart_and_needs_ten_valid_runs(tmp_path):
    for n in range(5):
        _score(tmp_path, f"grok-build.rename.cause.{n}", opened=n < 3)
        _score(tmp_path, f"grok-build.word-count.cause.{n}", opened=n < 1, called=n < 1, valid=n < 4)
    got = json.loads(ask(f"from pathlib import Path; print(json.dumps(R.cause(Path({str(tmp_path)!r}))))"))
    assert got == {"rename": {"valid": 5, "opened": 3, "called": 0}, "word-count": {"valid": 4, "opened": 1, "called": 1}, "complete": False,
                   "read": ["grok-build.rename.cause.0", "grok-build.rename.cause.1", "grok-build.rename.cause.2"]}


def test_total_budget_counts_every_folder_of_the_round(tmp_path):
    _score(tmp_path / "a", "x.rename.cause.1", usd=2.5)
    _score(tmp_path / "b", "y.rename.plain.1.attempt1", usd=1.5)
    assert ask(f"from pathlib import Path; print(R.round_spent(Path({str(tmp_path / 'a')!r})))") == "4.0"


def test_park_moves_the_live_folder_away_and_prepare_brings_it_back(tmp_path):
    code = f"""
from pathlib import Path
R.LIVE = Path({str(tmp_path)!r}) / 'live'; out = Path({str(tmp_path)!r}) / 'out'; out.mkdir(); R.LIVE.mkdir(); (R.LIVE / 'x').write_text('1')
R.park(out); a = R.LIVE.exists(); R.unpark(out); print(a, (R.LIVE / 'x').read_text(), (out / 'parked').exists())"""
    assert ask(code) == "False 1 False"


def test_the_sandbox_hides_every_other_run_folder():
    got = ask("from pathlib import Path; R.binary = lambda e: '/usr/bin/true'; print(R.seatbelt(R.LIVE / 'live' / 'x', 'codex'))", ONKC_PATH="neutral")
    lines = got.splitlines()
    deny = next(i for i, x in enumerate(lines) if x.startswith("(deny file-read* (regex") and "onkc-real" in x and "work-files" in x)
    allow = next(i for i, x in enumerate(lines) if x.startswith("(allow file-read* (subpath") and x.endswith('work-files"))'))
    live = next(i for i, x in enumerate(lines) if x.startswith("(deny file-read* (subpath") and x.endswith('work-files/live"))'))
    assert deny < allow < live
    assert any(x.startswith("(deny file-read-data (literal") for x in lines)


def test_the_opening_marker_is_in_the_skill_text():
    assert ask("print(R.SKILL_TEXT)") in (ROOT / "skills/onkc/SKILL.md").read_text()


def test_scores_are_written_in_one_step(tmp_path):
    f = tmp_path / "score.json"
    assert ask(f"from pathlib import Path; R.save(Path({str(f)!r}), {{'a': 1}}); print(sorted(x.name for x in Path({str(tmp_path)!r}).iterdir()))") == "['score.json']"
    assert json.loads(f.read_text()) == {"a": 1}


def test_arms_can_be_limited_to_two_hosts():
    code = "a = {st: R.pick(R.runs(st), 'claude-code,codex') for st in ('smoke', 'main', 'bare', 'new')}; print(json.dumps({k: [len(v), sorted({r['arm'] for r in v})] for k, v in a.items()}))"
    two = ["claude-code", "codex"]
    assert json.loads(ask(code)) == {"smoke": [6, two], "main": [78, two], "bare": [8, two], "new": [6, two]}
    assert json.loads(ask("print(json.dumps(R.pick(R.runs('main'), '') == R.runs('main')))")) is True
    assert "claude-cod" in ask("R.pick(R.runs('main'), 'claude-cod')")
    assert "no runs" in ask("R.pick(R.runs('cause'), 'codex')")
