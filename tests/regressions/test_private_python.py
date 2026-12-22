"""The 0.1.0 install command failed on Homebrew: its Python was 3.14 and refuses `pip install` (PEP 668)."""
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ONKC = ROOT / "scripts" / "onkc"
BARE = ("-S", "-E")  # no site-packages, so PyYAML and rdflib are missing


def run(home, *a, py=BARE, path=os.environ["PATH"], pre=""):
    """Run onkc with its own home. `pre` runs first in the same Python, to pose as another version."""
    code = f"import runpy, sys; {pre}\nsys.argv = {[str(ONKC), *map(str, a)]!r}\nrunpy.run_path({str(ONKC)!r}, run_name='__main__')"
    cmd = [sys.executable, *py, "-c", code] if pre else [sys.executable, *py, str(ONKC), *map(str, a)]
    return subprocess.run(cmd, capture_output=True, text=True, env={"HOME": str(home), "PATH": path})


def private(home, body):
    """A stand-in for the private environment's Python."""
    exe = home / ".local" / "share" / "onkc" / "venv" / "bin" / "python"
    exe.parent.mkdir(parents=True)
    exe.write_text("#!/bin/sh\n" + body)
    exe.chmod(0o755)
    return exe


def install(r):
    out = json.loads(r.stdout)
    assert (r.returncode, out["error"]) == (5, "missing-python-package"), r.stderr
    return out, [shlex.split(c) for c in out["install"].split(" && ")]


def test_the_install_command_makes_a_private_environment(tmp_path):
    out, (make, pip) = install(run(tmp_path, "status", "--state", "s"))
    venv = str(tmp_path / ".local" / "share" / "onkc" / "venv")
    assert make == [sys._base_executable, "-m", "venv", "--clear", venv]
    assert pip == [venv + "/bin/python", "-m", "pip", "install", "-r", str(ROOT / "requirements.txt")]
    assert "note" not in out
    assert not Path(venv).exists()  # onkc shows the command and installs nothing


NEW = "sys.version_info = (3, 14, 7, 'final', 0)"


def test_an_untested_python_is_not_used_for_the_environment(tmp_path):
    (tmp_path / "bin").mkdir()
    for n in ("python3.11", "python3.12"):
        (tmp_path / "bin" / n).write_text("#!/bin/sh\n")
        (tmp_path / "bin" / n).chmod(0o755)
    out, (make, _) = install(run(tmp_path, "status", "--state", "s", path=str(tmp_path / "bin"), pre=NEW))
    assert make[0] == str(tmp_path / "bin" / "python3.12") and "note" not in out


def test_no_tested_python_is_said(tmp_path):
    out, (make, _) = install(run(tmp_path, "status", "--state", "s", path=str(tmp_path), pre=NEW))
    assert make[0] == "python3.13"
    assert "3.11 to 3.13" in out["note"] and "3.14" in out["note"]


def test_the_private_environment_is_used_when_a_package_is_missing(tmp_path):
    private(tmp_path, 'printf "%s\\n" "$@"\nexit 7\n')
    r = run(tmp_path, "resolve", "--term", "active borrower", "")
    assert (r.returncode, r.stdout.split("\n")) == (7, [str(ONKC), "resolve", "--term", "active borrower", "", ""])


def test_a_python_with_both_packages_is_kept(tmp_path):
    pytest.importorskip("rdflib")
    private(tmp_path, "exit 7\n")
    assert run(tmp_path, "status", "--state", tmp_path / "s", py=()).returncode != 7


def test_an_incomplete_private_environment_gives_the_command_and_does_not_loop(tmp_path):
    venv = tmp_path / ".local" / "share" / "onkc" / "venv"
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True)
    _, (make, _) = install(run(tmp_path, "status", "--state", "s"))
    assert make[-1] == str(venv) and not make[0].startswith(str(venv))


def test_a_broken_private_environment_gives_the_command(tmp_path):
    exe = tmp_path / ".local" / "share" / "onkc" / "venv" / "bin" / "python"
    exe.parent.mkdir(parents=True)
    exe.symlink_to(tmp_path / "removed-by-an-upgrade")
    install(run(tmp_path, "status", "--state", "s"))
