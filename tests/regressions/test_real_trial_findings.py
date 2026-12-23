"""Defects that the first trial on a real project found. The data here is the invented enrollment pack, changed."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from conformance import outputs as O  # noqa: E402
from core.ingest import ingest  # noqa: E402
from core.okf import record_to_markdown  # noqa: E402
from core.snapshot import build_records  # noqa: E402
from core.sources import section  # noqa: E402
from views.mermaid import RendererMissing, render_svg, renderer  # noqa: E402
from views.render import mermaid_blocks, render, views  # noqa: E402

LOCK = json.loads((O.CON / "lock.json").read_text())["symbols"]
STUDENT, REGISTRATION, ADVISING = LOCK["STUDENT_CLASS"], LOCK["REGISTRATION_CLASS"], LOCK["ADVISING"]


@pytest.fixture
def pack():
    return json.loads((O.FIX / "manifest.json").read_text())


def claims(pack, entry):
    return next(e for e in pack["entries"] if e["entry_id"] == entry)["assertions"]


def add(pack, entry, subject, predicate, obj):
    claims(pack, entry).append({"subject": subject, "predicate": predicate, "object": obj, "basis": "observed"})


def records(pack):
    return build_records(ingest(pack, O.FIX, O.scope()), [])


def onkc(tmp_path, pack, command, *args, grants=None):
    scope = json.loads((O.CON / "evidence-scope.json").read_text())
    (tmp_path / "scope.json").write_text(json.dumps(dict(scope, grants=scope["grants"] if grants is None else grants)))
    (tmp_path / "manifest.json").write_text(json.dumps(pack))
    r = subprocess.run([sys.executable, str(ROOT / "scripts/onkc"), command, "--manifest", "manifest.json", "--scope", "scope.json",
                        "--fixture-root", str(O.FIX), *args], cwd=tmp_path, capture_output=True, text=True)
    assert "Traceback" not in r.stderr, r.stderr
    return r.returncode, json.loads(r.stdout)


def test_the_review_document_shows_every_admitted_claim(pack):
    add(pack, "registration-grain", REGISTRATION, "subClassOf", {"id": STUDENT})
    add(pack, "registration-grain", LOCK["STATUS"], "alias", {"value": "reg status"})
    recs = records(pack)
    doc = render(recs)
    names = {r["id"]: c["object"]["value"] for r in recs for c in r["claims"] if c["predicate"] == "label"}
    for c in (c for r in recs for c in r["claims"]):
        o = c["object"]
        v = names[o["id"]] if "id" in o else o["value"]
        for part in v if isinstance(v, list) else v.values() if isinstance(v, dict) else [v]:
            assert str(part) in doc, (c["predicate"], part)
        assert f"`{c['pin']['source_id']}`" in doc and f"section `{c['pin']['anchor']}`" in doc


def test_a_missing_value_reads_as_not_stated(pack):
    for e in pack["entries"]:
        e["assertions"] = [a for a in e["assertions"] if a["predicate"] not in ("validTo", "definition", "distinctBy")]
    doc = render(records(pack))
    assert doc.count("- Valid to: not stated") == 2 and doc.count("- Definition: not stated") >= 4
    assert "| 2026-10-01 | not stated | registered | not stated |" in doc


@pytest.mark.parametrize("entry,subject,predicate,obj", [
    ("roster-path", ADVISING, "appliesTo", {"id": STUDENT}),
    ("roster-path", LOCK["REGISTERS_FOR"], "domain", {"id": REGISTRATION}),
    ("roster-path", LOCK["STATUS"], "field", {"value": "extract.state"}),
    ("roster-path", LOCK["STATUS"], "datatype", {"value": "xsd:integer"}),
    ("roster-path", REGISTRATION, "label", {"value": "Sign-up"}),
])
def test_two_sources_that_disagree_do_not_stop_the_review(pack, entry, subject, predicate, obj):
    add(pack, entry, subject, predicate, obj)
    recs = records(pack)
    doc = render(recs)
    assert f"({predicate}): UNRESOLVED" in doc
    assert "CONFLICT: " in doc
    for r in recs:
        record_to_markdown(r)


def test_a_column_without_a_type_is_shown(pack):
    claims(pack, "registration-grain")[:] = [a for a in claims(pack, "registration-grain") if a["predicate"] != "datatype"]
    doc = render(records(pack))
    assert "type_not_stated student_id" in doc and "| registration.student_id [S3] | not stated |" in doc


def rename(pack, old, new):
    for a in claims(pack, "registration-grain"):
        if a["object"].get("value") == old:
            a["object"]["value"] = new


def test_columns_stay_with_their_own_table(pack):
    rename(pack, "registration.student_id", "school.dbo.registration.student_id")
    rename(pack, "registration.status", "school.dbo.state codes.current state")
    rename(pack, "registration.effective_date", "effective_date")
    recs = records(pack)
    got = {t["table"]: t["columns"] for t in views(recs)["schema"]}
    assert got == {"school.dbo.registration": ["student_id"], "school.dbo.state codes": ["current state"],
                   "table not stated": ["effective_date"]}
    assert "SCHOOL_DBO_STATE_CODES {\n        string current_state" in render(recs)


def test_every_lifecycle_is_shown(pack):
    add(pack, "registration-grain", STUDENT, "transition", {"value": {"from": "in school", "to": "left", "event": "a \"leave\" form"}})
    doc = render(records(pack))
    assert doc.count("stateDiagram-v2") == 2 and "in_school --> left" in doc


def test_messy_names_still_give_valid_diagrams_and_tables(pack):
    add(pack, "registration-grain", STUDENT, "transition", {"value": {"from": "in school", "to": "left/gone", "event": "a \"leave\" form"}})
    rename(pack, "registration.status", "dbo.state codes.current state")
    for a in claims(pack, "registration-grain"):
        if a["predicate"] == "label":
            a["object"]["value"] = {"status": "status | \"code\"\n(old)", "registers for": "signs up (for)"}.get(a["object"]["value"], a["object"]["value"])
    doc = render(records(pack))
    row = next(x for x in doc.splitlines() if x.startswith(f"| `{LOCK['STATUS']}`"))
    assert row.replace("\\|", "").count("|") == 9
    try:
        renderer()
    except RendererMissing:
        pytest.skip("no Mermaid renderer")
    assert len(render_svg(mermaid_blocks(doc))) == 5


@pytest.mark.parametrize("bad", [3, [3], "registered", []])
def test_a_status_set_that_is_not_a_list_of_text_is_refused(tmp_path, pack, bad):
    for a in claims(pack, "census-rule"):
        if a["predicate"] == "allowedStatus":
            a["object"]["value"] = bad
    code, out = onkc(tmp_path, pack, "render", "--out", "o.md")
    assert code == 0 and [r["predicate"] for r in out["refusals"] if r["reason"] == "invalid-value"] == ["allowedStatus"]
    assert "- Allowed status: not stated" in (tmp_path / "o.md").read_text()


def test_no_admitted_evidence_is_an_error(tmp_path, pack):
    code, out = onkc(tmp_path, pack, "ingest", grants=[])
    assert code == 3 and out["claims"] == [] and len(out["refusals"]) == len(pack["entries"])
    code, out = onkc(tmp_path, pack, "render", "--out", "o.md", grants=[])
    assert (code, out["error"]) == (2, "no-evidence") and len(out["refusals"]) == len(pack["entries"])
    code, out = onkc(tmp_path, pack, "seal", "--review", str(O.FIX / "review"), "--state", "state", grants=[])
    assert (code, out["error"]) == (2, "no-evidence")
    assert not (tmp_path / "o.md").exists() and not (tmp_path / "state").exists()


def test_a_section_ends_at_the_next_heading_with_or_without_an_anchor():
    text = "# Note\n## Rule {#rule}\nkeep\n### Detail\nkeep too\n```sh\n# a comment\n```\nstill\n## Other\nnot this\n"
    assert section(text, "rule") == "keep\n### Detail\nkeep too\n```sh\n# a comment\n```\nstill"


def test_a_table_under_the_next_plain_heading_is_not_read_as_rows(tmp_path, pack):
    text = "## Rows {#rows}\nNo rows yet.\n## Archive\n| id |\n|---|\n| 1 |\n"
    from core.sources import parse_rows
    assert parse_rows(section(text, "rows")) == []
