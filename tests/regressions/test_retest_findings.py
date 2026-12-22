"""Defects in the core that the real-model retest found (evals/real_models/RETEST-RESULTS.md)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "evals" / "real_models")]

import retest.tasks as LIB  # noqa: E402
from conformance import outputs as O  # noqa: E402
from exports.fidelity import check  # noqa: E402
from exports.mapping import build_graphs  # noqa: E402


@pytest.fixture(scope="module")
def library(tmp_path_factory):
    """The library loans data: M45's loan starts after the funding rule's one valid day."""
    d = tmp_path_factory.mktemp("lib")
    LIB._evidence(d, ROOT)
    LIB._state(d, ROOT, d / LIB.STATE, True)
    subprocess.run([sys.executable, str(ROOT / "scripts/onkc"), "export", "--state", LIB.STATE, "--out", "out"], cwd=d, check=True, capture_output=True)
    return d


def test_export_report_counts_no_row_that_starts_after_the_rule_ends(library):
    rules = {r["purpose"]: r for r in json.loads((library / "out/receipts/export.json").read_text())["fidelity"]["rules"]}
    assert (rules["funding-report"]["members"], rules["funding-report"]["as_of"]) == (["M14"], "2027-03-15")
    assert (rules["loan-reminders"]["members"], rules["loan-reminders"]["as_of"]) == (["M14", "M27", "M45"], "2027-05-31")


def test_members_from_the_exported_files_are_checked_against_the_core(library):
    snap = json.loads(next((library / LIB.STATE / "snapshots").glob("*.json")).read_text())
    prof = O.prof()
    graphs = build_graphs(snap["manifest"], snap["digest"], "t", prof)
    rows = next(iter(snap["rows"].values()))["rows"]
    assert check(snap["manifest"], graphs, rows, prof)["ok"]
    # The exported files lose the type of the date field, so they no longer say which rows count yet.
    graphs["shapes.ttl"] = [t for t in graphs["shapes.ttl"] if not str(getattr(t[2], "value", t[2])).endswith("XMLSchema#date")
                            or not str(t[1]).endswith("datatype")]
    assert check(snap["manifest"], graphs, rows, prof)["failure"] == "fail:members"


def test_review_document_names_its_own_ontology(library):
    text = (library / "evidence/review/ontology.md").read_text()
    assert text.splitlines()[0] == "# Library ontology review"
    assert "Enrollment" not in text and "invented" not in text and "REL-001" not in text
    assert '"Library ontology"' in (library / "out/ontology.ttl").read_text()


def test_the_enrollment_pilot_keeps_its_reviewed_bytes():
    from views.render import render
    assert render(O.sealed("a")["manifest"]["records"]).encode() == (O.FIX / "review/ontology.md").read_bytes()
