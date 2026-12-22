"""Defects found by the real-model screen (evals/real_models/RESULTS.md)."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "pack")]

import build  # noqa: E402
from conformance import outputs as O  # noqa: E402

SKILL = ROOT / "skills" / "onkc" / "SKILL.md"
SRC = ["--manifest", str(O.FIX / "manifest.json"), "--scope", str(O.CON / "evidence-scope.json")]


def onkc(*a, py=()):
    return subprocess.run([sys.executable, *py, str(ROOT / "scripts" / "onkc"), *map(str, a)], capture_output=True, text=True)


def test_skill_uses_no_variable_that_only_one_host_expands():
    assert "${" not in SKILL.read_text()
    assert (SKILL.parent / "../../scripts/onkc").resolve() == ROOT / "scripts" / "onkc"


def test_missing_python_package_is_named_with_the_install_command(tmp_path):
    r = onkc("status", "--state", tmp_path / "s", py=("-S", "-E"))  # -S: no site-packages
    out = json.loads(r.stdout)
    assert (r.returncode, out["error"], out["missing"]) == (5, "missing-python-package", "yaml")
    assert "Traceback" not in r.stderr
    req = Path(re.search(r"-r (\S+)", out["install"]).group(1))
    assert req == ROOT / "requirements.txt" and req in build.files()


def test_another_import_error_is_not_hidden(tmp_path):
    pkg = tmp_path / "p"
    (pkg / "scripts").mkdir(parents=True)
    (pkg / "scripts" / "onkc").write_bytes((ROOT / "scripts" / "onkc").read_bytes())
    r = subprocess.run([sys.executable, str(pkg / "scripts" / "onkc"), "status"], capture_output=True, text=True)
    assert r.returncode == 1 and "No module named 'onkc'" in r.stderr


def test_shipped_requirements_cover_every_import_with_the_locked_pins():
    names = {"yaml": "PyYAML", "rdflib": "rdflib"}
    got = {n for f in (ROOT / "src").rglob("*.py") for n in re.findall(r"^\s*(?:import|from) (\w+)", f.read_text(), re.M)}
    outside = got - set(sys.stdlib_module_names) - {p.stem for p in (ROOT / "src").rglob("*") if p.is_dir() or p.suffix == ".py"}
    assert outside == set(names)
    pins = (ROOT / "requirements.txt").read_text().split()
    assert {p.split("==")[0] for p in pins} == set(names.values())
    assert set(pins) <= set((ROOT / "offline" / "requirements.in").read_text().split())


def test_a_date_outside_every_rule_says_that_it_is_not_zero(tmp_path):
    from core.resolve import resolve
    snap = O.sealed("a")
    r = resolve(snap, "enrolled", "advising-outreach", "2027-01-01", approved=True)
    assert r["reason"] == "no-rule-in-effect"
    assert "cannot be determined" in r["note"] and "not a count of zero" in r["note"]
    assert "note" not in resolve(snap, "enrolled", "advising-outreach", "2026-10-01", approved=True)


def test_render_never_writes_into_the_evidence_folder(tmp_path):
    import shutil
    pack = tmp_path / "pack"
    shutil.copytree(O.FIX, pack)
    target = pack / "review" / "ontology.md"
    target.write_text("the reviewer's own words")
    r = onkc("render", *SRC, "--fixture-root", pack, "--out", target)
    assert (r.returncode, json.loads(r.stdout)["error"]) == (2, "output-inside-evidence")
    assert target.read_text() == "the reviewer's own words"
    assert onkc("render", *SRC, "--fixture-root", pack, "--out", tmp_path / "ontology.md").returncode == 0
