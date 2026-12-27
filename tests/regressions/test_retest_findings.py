"""Defects in the core that the real-model retest found (evals/real_models/RETEST-RESULTS.md)."""
import json
import shutil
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


@pytest.fixture
def exported(library):
    """The approved snapshot, a fresh copy of its exported graphs, and its rows."""
    snap = json.loads(next((library / LIB.STATE / "snapshots").glob("*.json")).read_text())
    prof = O.prof()
    graphs = build_graphs(snap["manifest"], snap["digest"], "t", prof)
    return snap["manifest"], graphs, [dict(r) for r in next(iter(snap["rows"].values()))["rows"]], prof


def _lose(graphs, fact):
    text = lambda x: str(getattr(x, "value", x))  # noqa: E731
    date = {t[0] for t in graphs["shapes.ttl"] if text(t[1]).endswith("#datatype") and text(t[2]).endswith("#date")}
    column = {t[2] for t in graphs["shapes.ttl"] if t[0] in date and text(t[1]).endswith("#path")}
    gone = {"type": ("shapes.ttl", lambda t: t[0] in date and text(t[1]).endswith("#datatype")),
            "field": ("ontology.ttl", lambda t: t[0] in column and text(t[1]).endswith("field")),
            "class": ("ontology.ttl", lambda t: text(t[1]).endswith("appliesTo"))}
    f, drop = gone[fact]
    kept = [t for t in graphs[f] if not drop(t)]
    assert len(kept) < len(graphs[f])
    graphs[f] = kept


@pytest.mark.parametrize("fact", ["type", "field", "class"])
@pytest.mark.parametrize("late_row", [True, False])
def test_an_export_that_lost_its_date_facts_fails(exported, fact, late_row):
    """Also when no row starts after a rule ends, where the member lists agree by luck."""
    manifest, graphs, rows, prof = exported
    if not late_row:
        rows = [dict(r, **{_date_col(rows): "2027-03-01"}) for r in rows]
    assert check(manifest, graphs, rows, prof)["ok"]
    _lose(graphs, fact)
    assert check(manifest, graphs, rows, prof)["failure"] == "fail:date-field"


def _date_col(rows):
    return next(k for k, v in rows[0].items() if str(v).startswith("2027-"))


def _funding(result):
    return next(r for r in result["rules"] if r["purpose"] == "funding-report")


def test_export_reads_dates_as_the_core_does(exported):
    manifest, graphs, rows, prof = exported
    col = _date_col(rows)
    for r in rows:
        r[col] = r[col].replace("-", "")
    result = check(manifest, graphs, rows, prof)
    assert result["ok"] and _funding(result)["members"] == ["M14"]


def test_a_row_that_counts_without_a_date_gives_no_list(exported):
    manifest, graphs, rows, prof = exported
    col = _date_col(rows)
    for r in rows:
        r[col] = ""
    result = check(manifest, graphs, rows, prof)
    assert result["ok"] and _funding(result)["members"] is None
    assert _funding(result)["members_not_determined"] == ["date value missing in at least one row that counts"]


def test_report_names_the_date_column(exported):
    manifest, graphs, rows, prof = exported
    assert _funding(check(manifest, graphs, rows, prof))["date_column"] == _date_col(rows)


def test_review_document_names_its_own_ontology(library):
    text = (library / "evidence/review/ontology.md").read_text()
    assert text.splitlines()[0] == "# Library ontology review"
    assert "Enrollment" not in text and "invented" not in text and "REL-001" not in text
    assert '"Library ontology"' in (library / "out/ontology.ttl").read_text()


def test_the_enrollment_pilot_keeps_its_reviewed_bytes():
    from views.render import render
    assert render(O.sealed("a")["manifest"]["records"]).encode() == (O.FIX / "review/ontology.md").read_bytes()


def test_a_wrong_date_column_fails_before_any_date_is_read(exported):
    """The date property mapped to a text column: a refusal, not a Python error."""
    manifest, graphs, rows, prof = exported
    text = lambda x: str(getattr(x, "value", x))  # noqa: E731
    date = {t[0] for t in graphs["shapes.ttl"] if text(t[1]).endswith("#datatype") and text(t[2]).endswith("#date")}
    column = {t[2] for t in graphs["shapes.ttl"] if t[0] in date and text(t[1]).endswith("#path")}
    status = next(k for k in rows[0] if "status" in k)
    graphs["ontology.ttl"] = [(t[0], t[1], type(t[2])(f"loan.{status}")) if t[0] in column and text(t[1]).endswith("field") else t
                              for t in graphs["ontology.ttl"]]
    assert check(manifest, graphs, rows, prof)["failure"] == "fail:date-field"


@pytest.fixture(scope="module")
def bad_date(tmp_path_factory):
    """The library data with a date that does not exist, sealed and approved."""
    d = tmp_path_factory.mktemp("bad")
    shutil.copytree(LIB.HERE / "sources", d / "from" / "sources")
    loan = d / "from" / "sources" / "dekc" / "loan.md"
    assert "2027-04-02" in loan.read_text()
    loan.write_text(loan.read_text().replace("2027-04-02", "2027-02-30"))
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(LIB, "HERE", d / "from")
        LIB._evidence(d, ROOT)
    LIB._state(d, ROOT, d / LIB.STATE, True)
    return d


@pytest.mark.parametrize("command", [
    ["resolve", "--term", "active borrower", "--purpose", "funding-report", "--as-of", "2027-03-15"],
    ["export", "--out", "out"]])
def test_an_invalid_row_date_is_reported_as_json(bad_date, command):
    r = subprocess.run([sys.executable, str(ROOT / "scripts/onkc"), *command, "--state", LIB.STATE], cwd=bad_date, capture_output=True, text=True)
    assert "Traceback" not in r.stderr
    out = json.loads(r.stdout)
    assert (r.returncode, out["error"], out["value"]) == (2, "invalid-row-date", "2027-02-30")
    assert "not a valid YYYY-MM-DD date" in out["note"] and "nobody" not in out["note"]
    assert not (bad_date / "out").exists()
