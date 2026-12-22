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

