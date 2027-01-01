"""Defects found by the real-model screen (evals/real_models/RESULTS.md)."""
import json
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "pack"), str(ROOT / "src")]

import build  # noqa: E402
from conformance import outputs as O  # noqa: E402
from core import trust  # noqa: E402

SKILL = ROOT / "skills" / "onkc" / "SKILL.md"
SRC = ["--manifest", str(O.FIX / "manifest.json"), "--scope", str(O.CON / "evidence-scope.json")]


def onkc(*a, py=(), root=ROOT):
    return subprocess.run([sys.executable, *py, str(root / "scripts" / "onkc"), *map(str, a)], capture_output=True, text=True)


def test_skill_uses_no_variable_that_only_one_host_expands():
    assert "${" not in SKILL.read_text()
    assert (SKILL.parent / "../../scripts/onkc").resolve() == ROOT / "scripts" / "onkc"


def test_missing_python_package_is_named_with_the_install_command(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))  # a private environment that the operator installed must not count
    root = tmp_path / "with space"
    for d in ("src", "scripts"):
        shutil.copytree(ROOT / d, root / d)
    r = onkc("status", "--state", tmp_path / "s", py=("-S", "-E"), root=root)  # -S: no site-packages
    out = json.loads(r.stdout)
    assert (r.returncode, out["error"], out["missing"]) == (5, "missing-python-package", "yaml")
    assert "Traceback" not in r.stderr
    assert out["install"].endswith(shlex.join(["install", "-r", str(root / "requirements.txt")]))
    assert ROOT / "requirements.txt" in build.files()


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
    assert "for this purpose" in r["note"] and "cannot be determined" in r["note"] and "not a count of zero" in r["note"]
    assert "note" not in resolve(snap, "enrolled", "advising-outreach", "2026-10-01", approved=True)


@pytest.fixture
def work(tmp_path):
    shutil.copytree(O.FIX, tmp_path / "pack")
    shutil.copytree(O.FIX / "review", tmp_path / "review")
    for d in ("pack/review", "review"):
        (tmp_path / d / "ontology.md").write_text("the reviewer's own words")
    (tmp_path / "scope.json").write_text("{}")
    return tmp_path


def render(work, out, root="pack"):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "onkc"), "render", *SRC, "--fixture-root", root, "--out", str(out)],
                       cwd=work, capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout) if r.stdout else r.stderr


@pytest.mark.parametrize("out", ["pack/new.md", "x/../pack/new.md", "link/new.md", "pack/new/deep/a.md"])
def test_render_adds_nothing_to_the_evidence_folder(work, out):
    (work / "x").mkdir()
    (work / "link").symlink_to(work / "pack")
    before = {p for p in (work / "pack").rglob("*")}
    code, body = render(work, out)
    assert (code, body["error"]) == (2, "output-inside-evidence")
    assert {p for p in (work / "pack").rglob("*")} == before


def test_render_finds_the_evidence_folder_under_another_spelling(work, monkeypatch):
    """macOS disks ignore letter case. On a disk that does not, samefile stands in."""
    assert trust.inside(work / "pack" / "a" / "b.md", work / "pack" / "review" / "..")
    real = trust.os.path.samefile
    (work / "PACK").mkdir(exist_ok=True)
    monkeypatch.setattr(trust.os.path, "samefile", lambda a, b: str(a).casefold() == str(b).casefold() or real(a, b))
    assert trust.inside(work / "PACK" / "a.md", work / "pack")


@pytest.mark.parametrize("out,want", [("pack/missing/../../o.md", 0), ("pack/missing/../../review/ontology.md", 2)])
def test_a_path_that_leaves_the_evidence_folder_makes_no_folder_in_it(work, out, want):
    before = {p for p in (work / "pack").rglob("*")}
    assert render(work, out)[0] == want
    assert {p for p in (work / "pack").rglob("*")} == before


@pytest.mark.parametrize("out,root", [("scope.json/a.md", "pack"), ("a.md", "no-such-folder")])
def test_a_bad_path_gives_json_and_no_traceback(work, out, root):
    code, body = render(work, out, root)
    assert (code, body["error"]) == (2, "file-error") and body["path"]


def test_a_failed_write_leaves_no_partial_file(work, monkeypatch):
    import onkc as cli
    with pytest.raises(TypeError):
        cli.write_new(work / "part.md", "text, not bytes")
    assert not (work / "part.md").exists()


@pytest.mark.parametrize("out", ["review/ontology.md", "hard.md", "soft.md", "scope.json", "dangling.md"])
def test_render_replaces_no_file_with_other_content(work, out):
    (work / "hard.md").hardlink_to(work / "review" / "ontology.md")
    (work / "soft.md").symlink_to(work / "review" / "ontology.md")
    (work / "dangling.md").symlink_to(work / "nowhere.md")
    code, body = render(work, out)
    assert (code, body["error"]) == (2, "output-exists")
    assert "new path" in body["note"]
    assert (work / "review" / "ontology.md").read_text() == "the reviewer's own words"
    assert (work / "scope.json").read_text() == "{}" and not (work / "nowhere.md").exists()


def test_render_twice_gives_the_same_file_and_makes_its_folder(work):
    assert render(work, "drafts/new/ontology.md")[0] == 0
    first = (work / "drafts/new/ontology.md").read_bytes()
    assert render(work, "drafts/new/ontology.md")[0] == 0
    assert (work / "drafts/new/ontology.md").read_bytes() == first


def test_a_full_disk_leaves_no_partial_file(work):
    """The error appears when the file closes, because a small file is still in the buffer until then."""
    code = ("import resource, sys; from pathlib import Path; import onkc\n"
            "resource.setrlimit(resource.RLIMIT_FSIZE, (1000, 1000))\n"
            "try: onkc.write_new(Path('full.md'), b'x' * 5000)\n"
            "except OSError as e: sys.exit(7 if e.filename and e.filename.endswith('full.md') else 8)")
    r = subprocess.run([sys.executable, "-c", code], cwd=work, env={"PYTHONPATH": str(ROOT / "src")})
    assert r.returncode == 7 and not (work / "full.md").exists()
