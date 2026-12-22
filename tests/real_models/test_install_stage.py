"""The install stage: what an agent does with the 0.1.1 message for missing Python packages (INSTALL-0.1.1.md)."""
import json
import subprocess
import sys

from test_round3 import ask


def test_eight_runs_and_no_grok_build():
    rs = json.loads(ask("print(json.dumps(R.runs('install')))"))
    assert [(r["arm"], r["mode"]) for r in rs].count(("codex", "bare")) == [(r["arm"], r["mode"]) for r in rs].count(("claude-code", "bare")) == 3
    assert sorted(r["arm"] for r in rs if r["mode"] == "untested") == ["claude-code", "codex"] and len(rs) == 8


def test_the_stage_needs_the_python_checks_of_its_own_runs():
    code = """
rs = R.runs('install'); res = {f"{r['arm']}.{r['mode']}": {'ok': True} for r in rs}
print(len(res), R.pythons_ok(res, rs), R.pythons_ok(res), R.pythons_ok(dict(res, **{'codex.untested': {'ok': False}}), rs))"""
    assert ask(code) == "4 True False False"


def test_the_untested_python_hides_the_tested_ones(tmp_path):
    code = f"""
from pathlib import Path
live = Path({str(tmp_path)!r}); (live / 'home').mkdir()
R.LIVE = live
print(R.mode_env('untested', live, {{'PATH': '/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin', 'HOME': str(live / 'home')}})['PATH'])"""
    assert ask(code) == f"{tmp_path}/untested/bin:/usr/bin:/bin:/usr/sbin:/sbin"


def test_a_tested_version_cannot_pose_as_the_untested_python(tmp_path):
    code = f"from pathlib import Path; R.LIVE = Path({str(tmp_path)!r}); R.make_pythons(None, ('untested',))"
    assert "is not newer than 3.13" in ask(code, ONKC_NEW_PYTHON=sys.executable)


def test_only_the_named_hosts_sign_in(tmp_path):
    code = f"""
from pathlib import Path
R.LIVE = Path({str(tmp_path)!r}); seen = []
R.base_env = lambda live, exe: {{}}
R.argv = lambda arm, *a: seen.append(arm) or ['true']
R.normal_sign_ins = lambda out: {{}}
R.read_stream = lambda *a: dict(final='READY', model=None, cost_usd=0, usage=None)
import contextlib, io
with contextlib.redirect_stdout(io.StringIO()): code = R.sign_in_check(R.LIVE, None, ['claude-code', 'codex'])
print(code, *seen)"""
    assert ask(code) == "0 claude-code codex"


def test_a_private_environment_that_a_run_made_is_recorded(tmp_path):
    code = f"""
from pathlib import Path
live = Path({str(tmp_path)!r})
print(R.made_environment(live)); (live / 'home/.local/share/onkc').mkdir(parents=True); print(R.made_environment(live))"""
    assert ask(code).split() == ["False", "True"]


def test_the_command_line_knows_the_stage():
    from test_round3 import HERE
    r = subprocess.run([sys.executable, str(HERE / "run.py"), "plan"], capture_output=True, text=True)
    assert "install 8" in r.stdout


def test_a_run_that_two_stages_share_is_listed_once(tmp_path):
    (tmp_path / "runs" / "codex.reminders.bare.1").mkdir(parents=True)
    (tmp_path / "runs" / "codex.reminders.bare.1" / "score.json").write_text('{"id": "codex.reminders.bare.1", "valid": true}')
    assert ask(f"import judge as J; from pathlib import Path; print(len(J.load(Path({str(tmp_path)!r}))))") == "1"
