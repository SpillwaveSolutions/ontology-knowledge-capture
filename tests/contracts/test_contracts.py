"""Ticket A: the contract lock passes, and its negative vectors fail for named reasons."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from conformance import contracts  # noqa: E402

CONTRACT = ROOT / "contracts" / "rel-001" / "v1"
FIX = ROOT / "fixtures" / "enrollment" / "v1"


def test_contracts_pass_offline():
    out = subprocess.run([str(ROOT / "scripts" / "conformance"), "contracts", "--offline"],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "contracts: ok" in out.stdout


def test_release_gate_namespace_decided_pins_still_open():
    # Q-011 is decided, so only the open tool and host pins (ticket D) block a release.
    codes = {c for c, _ in contracts.check(release=True, verbose=False)}
    assert "namespace-unapproved" not in codes
    assert "pin-open" in codes


def test_oracle_rebuild_is_byte_identical(tmp_path):
    """Regenerating the contract from the oracle reproduces the committed bytes."""
    before = json.loads((CONTRACT / "lock.json").read_text())
    work = tmp_path / "repo"
    for d in ("contracts", "fixtures", "offline"):
        shutil.copytree(ROOT / d, work / d)
    subprocess.run([sys.executable, str(work / "contracts/rel-001/v1/oracle/build_contract.py")],
                   check=True, capture_output=True)
    after = json.loads((work / "contracts/rel-001/v1/lock.json").read_text())
    assert after == before


def _copy_repo(tmp_path):
    work = tmp_path / "repo"
    for d in ("contracts", "fixtures", "offline", "conformance"):
        shutil.copytree(ROOT / d, work / d, ignore=shutil.ignore_patterns("__pycache__"))
    return work


def _run_check(work):
    code = (
        "import sys; sys.path.insert(0, %r); from conformance import contracts; "
        "print('\\n'.join(c for c, _ in contracts.check(verbose=False)))" % str(work)
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    return set(out.stdout.split())


def test_tampered_byte_is_named(tmp_path):
    work = _copy_repo(tmp_path)
    p = work / "fixtures/enrollment/v1/sources/pkc/decisions/advising.md"
    p.write_text(p.read_text().replace("2026-12-31", "2026-12-30"))
    codes = _run_check(work)
    assert {"inventory-drift", "sha256-mismatch"} <= codes


def test_expected_answers_are_not_runtime_inputs():
    lock = json.loads((CONTRACT / "lock.json").read_text())
    for r in lock["runtime_inputs"]:
        assert not r.startswith("fixtures/enrollment/v1/expected")


def test_denied_marker_only_in_denied_source():
    marker = "DENIED-V1-7Q"
    hits = [p.relative_to(ROOT).as_posix() for p in (ROOT / "fixtures").rglob("*")
            if p.is_file() and marker in p.read_text(encoding="utf-8", errors="ignore")]
    assert hits == ["fixtures/enrollment/v1/sources/pkc/decisions/restricted.md"]


def test_schema_validates_fixture_documents():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((CONTRACT / "schema.json").read_text())

    def validate(doc, name):
        jsonschema.validate(doc, {"$ref": f"#/$defs/{name}", **schema})

    for m in (FIX / "manifest.json", FIX / "revisions/b/manifest.json", FIX / "holdout/manifest.json"):
        validate(json.loads(m.read_text()), "manifest")
    for label in ("a", "b", "holdout"):
        validate(json.loads((FIX / f"expected/snapshot-{label}.json").read_text())["manifest"], "snapshot_manifest")
    for ev in json.loads((CONTRACT / "review-replay.json").read_text())["events"]:
        validate(ev, "review_event")
    validate(json.loads((CONTRACT / "evidence-scope.json").read_text()), "evidence_scope")
