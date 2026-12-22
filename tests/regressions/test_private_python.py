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
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60, cwd=home, env={"HOME": str(home), "PATH": path})


def private(home, body):
    """A stand-in for the private environment's Python."""
    exe = home / ".local" / "share" / "onkc" / "venv" / "bin" / "python"
    exe.parent.mkdir(parents=True)
    (exe.parents[1] / "pyvenv.cfg").touch()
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


@pytest.mark.parametrize("cfg", (None, ""))
def test_a_damaged_pyvenv_cfg_does_not_loop(tmp_path, cfg):
    venv = tmp_path / ".local" / "share" / "onkc" / "venv"
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True)
    (venv / "pyvenv.cfg").unlink()
    if cfg is not None:
        (venv / "pyvenv.cfg").write_text(cfg)
    r = run(tmp_path, "status", "--state", "s")  # ends within the time limit
    if r.returncode:  # 0 when the damaged environment falls back to a system folder that has PyYAML, as on Debian
        _, (make, _) = install(r)
        assert not make[0].startswith(str(venv))  # --clear would remove it


def test_a_damaged_environment_is_not_its_own_base(tmp_path):
    venv = tmp_path / ".local" / "share" / "onkc" / "venv"
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True)
    (venv / "pyvenv.cfg").write_text("")
    r = subprocess.run([str(venv / "bin" / "python"), "-S", "-E", str(ONKC), "status", "--state", "s"], capture_output=True, text=True,
                       timeout=60, cwd=tmp_path, env={"HOME": str(tmp_path), "ONKC_RESTARTED": "1"})
    _, (make, _) = install(r)
    assert Path(make[0]).is_file() and venv not in Path(make[0]).parents


@pytest.mark.parametrize("folder", (False, True))
def test_a_private_python_that_cannot_start_gives_the_command(tmp_path, folder):
    exe = private(tmp_path, "")
    if folder:
        exe.unlink()
        exe.mkdir()
    else:
        exe.write_bytes(b"\0\0\0")
    install(run(tmp_path, "status", "--state", "s"))


def test_no_home_folder_is_not_an_error(tmp_path):
    no_home = "import pathlib; pathlib.Path.home = classmethod(lambda c: (_ for _ in ()).throw(RuntimeError()))"
    install(run(tmp_path, "status", "--state", "s", pre=no_home))


def test_a_closed_home_folder_is_not_an_error(tmp_path):
    """A host's sandbox can refuse every read in the home folder."""
    private(tmp_path, "exit 7\n")
    closed = ("import os; real = os.stat\ndef stat(p, *a, **k):\n    if str(p).endswith('pyvenv.cfg'): raise PermissionError(1, 'no')\n"
              "    return real(p, *a, **k)\nos.stat = stat")
    install(run(tmp_path, "status", "--state", "s", pre=closed))


@pytest.mark.parametrize("copies", (False, True))
def test_a_private_python_on_the_path_is_not_named(tmp_path, copies):
    """--clear removes it, so the command must start with another one: the Python that it links to, or the next on the path."""
    venv = tmp_path / ".local" / "share" / "onkc" / "venv"
    real = tmp_path / "bin" / "python3.12"
    for exe in (real, venv / "bin" / "python3.13"):
        exe.parent.mkdir(parents=True)
    real.write_text("#!/bin/sh\n")
    real.chmod(0o755)
    if copies:
        (venv / "bin" / "python3.13").write_text("#!/bin/sh\n")
        (venv / "bin" / "python3.13").chmod(0o755)
    else:
        (venv / "bin" / "python3.13").symlink_to(real)
    out, (make, _) = install(run(tmp_path, "status", "--state", "s", path=f"{venv / 'bin'}:{real.parent}", pre=NEW))
    assert make[0] == str(real) and "note" not in out
