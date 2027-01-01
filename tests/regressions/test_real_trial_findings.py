"""Defects that the first trial on a real project found. The data here is the invented enrollment pack, changed."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "tests")]

from conformance import outputs as O  # noqa: E402
from git_project import commit_list  # noqa: E402
from core.ingest import ingest  # noqa: E402
from core.okf import record_to_markdown  # noqa: E402
from core.pipeline import load_json  # noqa: E402
from core.snapshot import build_records  # noqa: E402
from core.sources import EvidenceScope, section, table  # noqa: E402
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
    shutil.copytree(O.FIX, tmp_path / "pack", ignore=shutil.ignore_patterns("expected"), dirs_exist_ok=True)
    commit_list(tmp_path, dict(scope, grants=scope["grants"] if grants is None else grants))
    (tmp_path / "manifest.json").write_text(json.dumps(pack))
    r = subprocess.run([sys.executable, str(ROOT / "scripts/onkc"), command, "--manifest", "manifest.json",
                        "--fixture-root", "pack", *args], cwd=tmp_path, capture_output=True, text=True)
    assert "Traceback" not in r.stderr, r.stderr
    return r.returncode, json.loads(r.stdout)


def block(doc, rid):
    """The part of the document about one record: its list, or its row in the table of columns."""
    rows = [x for x in doc.splitlines() if x.startswith(f"| `{rid}`") and "[S" in x]
    return rows[0] if rows else doc.split(f"- ID: `{rid}`")[1].split("\n#")[0]


def test_the_review_document_shows_every_admitted_claim_with_its_record(pack):
    add(pack, "registration-grain", REGISTRATION, "subClassOf", {"id": STUDENT})
    add(pack, "registration-grain", LOCK["STATUS"], "alias", {"value": "reg status"})
    recs = records(pack)
    doc = render(recs)
    names = {r["id"]: c["object"]["value"] for r in recs for c in r["claims"] if c["predicate"] == "label"}
    number = {tuple(x.split("`")[i] for i in (1, 5)): x[2:].split(":")[0] for x in doc.split("## Sources")[1].splitlines() if x}
    twins = {LOCK["STUDENT_CONCEPT"]: STUDENT, LOCK["REGISTRATION_CONCEPT"]: REGISTRATION}
    for r in recs:
        assert f"`{r['id']}`" in doc
        text = block(doc, twins.get(r["id"], r["id"]))
        for c in r["claims"]:
            o = c["object"]
            v = names[o["id"]] if "id" in o else o["value"]
            want = ", ".join(v) if isinstance(v, list) else f"{v['from']} to {v['to']}, when {v['event']}" if isinstance(v, dict) else str(v)
            if c["predicate"] == "conceptOf":
                want = r["id"]
            mark = number[c["pin"]["source_id"], c["pin"]["anchor"]] + (" inferred" if c["basis"] == "inferred" else "")
            shown = [x for x in re.split(r"\n| \| | vs ", text) if want in x and mark in x.rsplit("[", 1)[-1]]
            assert shown, (r["id"], c["predicate"], want, mark)


@pytest.mark.parametrize("target", ["STATUS", "CENSUS"])
def test_a_concept_of_a_column_or_rule_is_shown(pack, target):
    new = "01MAAYBR0ZZZZZZZZZZZZZZZZZ"
    pack["subjects"].append({"id": new, "type": "OntologyConcept", "kind": "concept"})
    label = next(a["object"] for e in pack["entries"] for a in e["assertions"] if a["subject"] == LOCK[target] and a["predicate"] == "label")
    entry = "registration-grain" if target == "STATUS" else "census-rule"
    add(pack, entry, new, "label", label)
    add(pack, entry, new, "conceptOf", {"id": LOCK[target]})
    assert "- Concept of: " in block(render(records(pack)), new)


def test_a_concept_that_differs_from_its_class_is_shown(pack):
    add(pack, "roster-path", LOCK["STUDENT_CONCEPT"], "alias", {"value": "pupil"})
    assert "- Other name: pupil [S6]" in block(render(records(pack)), LOCK["STUDENT_CONCEPT"])


def test_a_record_whose_kind_and_type_differ_is_shown(pack):
    next(s for s in pack["subjects"] if s["id"] == ADVISING)["type"] = "OntologyConcept"
    assert "- Purpose: advising-outreach" in block(render(records(pack)), ADVISING)


def test_source_text_cannot_hide_or_fake_anything(pack):
    evil = "real <!-- text --> [S1] `x` *y* _z_ __init__ student_id &lt; a\\b"
    for a in claims(pack, "registration-grain"):
        if a["predicate"] == "definition" and a["subject"] == STUDENT:
            a["object"]["value"] = evil
    line = next(x for x in block(render(records(pack)), STUDENT).splitlines() if x.startswith("- Definition"))
    assert line == r"- Definition: real &lt;!-- text --&gt; \[S1\] \`x\` \*y\* \_z\_ \_\_init\_\_ student_id &amp;lt; a\\b [S3 inferred]"


def test_values_and_names_that_look_alike_are_told_apart(pack):
    for a in claims(pack, "roster-path"):
        if a["predicate"] == "allowedStatus":
            a["object"]["value"] = ["on-leave, registered"]
    for a in claims(pack, "registration-grain"):
        if a["predicate"] == "label" and a["subject"] == LOCK["STUDENT_ID"]:
            a["object"]["value"] = "status"
    doc = render(records(pack))
    assert "- Allowed status: CONFLICT: " in block(doc, ADVISING)
    assert '"on-leave, registered" [S6]' in block(doc, ADVISING) and " on-leave, registered [S2]" in block(doc, ADVISING)
    assert f"- Counted once by: status (`{LOCK['STUDENT_ID']}`) [S2]" in block(doc, ADVISING)
    assert f"- Status column: status (`{LOCK['STATUS']}`) [S2]" in block(doc, ADVISING)


def test_names_that_differ_only_in_punctuation_stay_apart_in_diagrams(pack):
    rename(pack, "registration.student_id", "a.b.id")
    rename(pack, "registration.status", "a_b.id")
    add(pack, "registration-grain", REGISTRATION, "transition", {"value": {"from": "on leave", "to": "on-leave", "event": "form"}})
    doc = render(records(pack))
    assert "    A_B {" in doc and "    A_B_2 {" in doc and "on_leave --> on_leave_2 : form" in doc


def test_a_missing_value_reads_as_not_stated(pack):
    for e in pack["entries"]:
        e["assertions"] = [a for a in e["assertions"] if a["predicate"] not in ("validTo", "definition", "distinctBy")]
    claims(pack, "registration-grain")[:] = [a for a in claims(pack, "registration-grain") if (a["subject"], a["predicate"]) != (REGISTRATION, "label")]
    doc = render(records(pack))
    assert "- Name: not stated" in block(doc, REGISTRATION)
    assert doc.count("- Valid to: not stated") == 2 and doc.count("- Definition: not stated") >= 4
    assert "| 2026-10-01 | open | registered | not stated |" in doc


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
    rename(pack, "registration.status", "school.dbo.state codes.1st state")
    rename(pack, "registration.effective_date", "effective_date")
    recs = records(pack)
    got = {t["table"]: t["columns"] for t in views(recs)["schema"]}
    assert got == {"school.dbo.registration": ["student_id"], "school.dbo.state codes": ["1st state"],
                   "table not stated": ["effective_date"]}
    assert "SCHOOL_DBO_STATE_CODES {\n        string c_1st_state" in render(recs)


def test_every_lifecycle_is_shown(pack):
    add(pack, "registration-grain", STUDENT, "transition", {"value": {"from": "in school", "to": "left", "event": "a \"leave\" form"}})
    doc = render(records(pack))
    assert doc.count("stateDiagram-v2") == 2 and "in_school --> left" in doc


def test_messy_names_still_give_valid_diagrams_and_tables(pack):
    add(pack, "registration-grain", STUDENT, "transition", {"value": {"from": "in school", "to": "left/gone", "event": "a \"leave\" form"}})
    rename(pack, "registration.status", "dbo.state codes.1st state")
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


def set_status(pack, entry, value):
    for a in claims(pack, entry):
        if a["predicate"] == "allowedStatus":
            a["object"]["value"] = value


def test_a_reference_to_a_concept_says_so(pack):
    """The dates of a rule are read from the class, so a rule on the concept counts other members."""
    add(pack, "roster-path", ADVISING, "appliesTo", {"id": LOCK["REGISTRATION_CONCEPT"]})
    text = block(render(records(pack)), ADVISING)
    assert "Registration [S2]" in text and f"Registration (concept, `{LOCK['REGISTRATION_CONCEPT']}`) [S6]" in text


@pytest.mark.parametrize("other,shown", [("on  leave", "on \\\\u0020leave"), ("on\u00a0leave", "on\\\\u00a0leave"), ("on\u200b leave", "on\\\\u200b leave")])
def test_characters_that_a_reader_cannot_see_are_written_out(pack, other, shown):
    set_status(pack, "roster-path", [other, "x,y"])
    set_status(pack, "outreach-rule", ["on leave", "x,y"])
    text = block(render(records(pack)), ADVISING)
    assert f'"{shown}", "x,y" [S6]' in text and '"on leave", "x,y" [S2]' in text


def test_the_overview_marks_a_conflict(pack):
    add(pack, "roster-path", ADVISING, "purpose", {"value": "newsletter"})
    row = next(x for x in render(records(pack)).splitlines() if x.startswith(f"| `{ADVISING}`"))
    assert re.search("CONFLICT: (newsletter vs advising-outreach|advising-outreach vs newsletter) ", row)


def test_every_part_of_a_status_change_is_shown(pack):
    for a in claims(pack, "registration-status-lifecycle"):
        a["object"]["value"]["guard"] = "dean approves"
    assert 'when leave starts also `{"guard": "dean approves"}` [S5]' in block(render(records(pack)), REGISTRATION)


def test_an_invisible_character_in_text_is_written_out(pack):
    add(pack, "roster-path", ADVISING, "alias", {"value": "on\u200bleave"})
    assert "on\\\\u200bleave [S6]" in block(render(records(pack)), ADVISING)


def test_render_lists_the_refused_sources(tmp_path, pack):
    code, out = onkc(tmp_path, pack, "render", "--out", "o.md")
    assert code == 0 and [(r["entry_id"], r["reason"]) for r in out["refusals"]] == [("restricted-policy", "not-granted")]


@pytest.mark.parametrize("predicate,obj,reason", [
    ("transition", {"value": "on leave"}, "invalid-value"), ("alias", {}, "invalid-value"), ("subClassOf", {"value": "Student"}, "invalid-value"),
     ("colour", {"value": "red"}, "unknown-predicate")])
def test_other_unusable_claims_stop_the_review(tmp_path, pack, predicate, obj, reason):
    add(pack, "registration-grain", REGISTRATION, predicate, obj)
    for command in (["render", "--out", "o.md"], ["ingest", "--records-out", "records"]):
        code, out = onkc(tmp_path, pack, *command)
        assert (code, out["error"]) == (2, "invalid-claims")
        assert [(r["reason"], r["predicate"]) for r in out["refusals"]] == [(reason, predicate)]
    assert not (tmp_path / "records").exists()


@pytest.mark.parametrize("bad", [3, [3], "registered", []])
def test_an_unusable_status_set_stops_the_review(tmp_path, pack, bad):
    """Leaving the claim out would also leave out the conflict that it is part of."""
    set_status(pack, "outreach-rule", bad)
    given = ["--dispositions", str(O.FIX / "review/dispositions.json")]
    for command in (["render", "--out", "o.md"], ["render", "--out", "o.md", *given], ["seal", "--review", str(O.FIX / "review"), "--state", "state"]):
        code, out = onkc(tmp_path, pack, *command)
        assert (code, out["error"]) == (2, "invalid-claims")
        assert [(r["entry_id"], r["reason"], r["predicate"]) for r in out["refusals"]] == [("outreach-rule", "invalid-value", "allowedStatus")]
    assert not (tmp_path / "o.md").exists() and not (tmp_path / "state").exists()


def test_dispositions_that_do_not_fit_are_reported(tmp_path, pack):
    given = ["--dispositions", str(O.FIX / "review/dispositions.json")]
    code, out = onkc(tmp_path, pack, "ingest", "--records-out", "records", *given, grants=[])
    assert code == 3 and out["refusals"] and not (tmp_path / "records").exists()
    grants = [g for g in json.loads((O.CON / "evidence-scope.json").read_text())["grants"] if g["anchor"] != "roster-path"]
    code, out = onkc(tmp_path, pack, "render", "--out", "o.md", *given, grants=grants)
    assert (code, out["error"]) == (2, "disposition-mismatch") and "roster-path" in {r["entry_id"] for r in out["refusals"]}
    set_status(pack, "roster-path", ["on-leave", "registered"])
    code, out = onkc(tmp_path, pack, "render", "--out", "o.md", *given)
    assert (code, out["error"]) == (2, "disposition-mismatch") and not (tmp_path / "o.md").exists()


def test_no_admitted_evidence_is_an_error(tmp_path, pack):
    code, out = onkc(tmp_path, pack, "ingest", grants=[])
    assert code == 3 and out["claims"] == [] and len(out["refusals"]) == len(pack["entries"])
    code, out = onkc(tmp_path, pack, "render", "--out", "o.md", grants=[])
    assert (code, out["error"]) == (2, "no-evidence") and len(out["refusals"]) == len(pack["entries"])
    code, out = onkc(tmp_path, pack, "seal", "--review", str(O.FIX / "review"), "--state", "state", grants=[])
    assert (code, out["error"]) == (2, "no-evidence")
    assert not (tmp_path / "o.md").exists() and not (tmp_path / "state").exists()


@pytest.mark.parametrize("text,want", [
    ("# Note\n## Rule {#rule}\nkeep\n### Detail\n```sh\n# a comment\n```\nstill\n## Other\nnot this\n", "keep\n### Detail\n```sh\n# a comment\n```\nstill"),
    ("## Rule {#rule}\nkeep\n   ## Archive\nnot this\n", "keep"),
    ("```x```\n## Rule {#rule}\n```y``` is code\n## Other {#other}\nnot this\n", "```y``` is code"),
    ("```md\n## Rule {#rule}\nan example\n```\n## Rule {#rule}\nkeep\n", "keep"),
    ("## Rule {#rule}\n```md\n### Sample {#sample}\n```\nkeep\n## Archive\nnot this\n", None),
    ("## Rule {#rule}\n```md\n   ### Sample {#sample}\n```\nkeep\n", None),
    ("## Rule {#rule}\n```sh\nnever closed\n## Archive\nnot this\n", None),
    ("## Rule {#rule}\n```sh\nnever closed\n  ## Other {#other}\nnot this\n", None),
])
def test_where_a_section_ends(text, want):
    assert section(text, "rule") == want


@pytest.mark.parametrize("body,want", [
    ("| not a table", None), ("text", None), ("|---|", None), ("| some text\n| more text", None), ("| a | b |\n|---|\n| 1 |", None),
    ("| id |\n|---|", []), ("| id |\n|---|\n| 1 |", [{"id": "1"}]),
    ("```md\n| id |\n|---|\n| example |\n```\n\n| id |\n|:--|\n| real |\n\ntext\n| id |\n|---|\n| later |", [{"id": "real"}]),
    ("```md\n| id |\n|---|\n| example |\n```", None)])
def test_what_counts_as_a_table(body, want):
    assert table(body) == want


def test_rows_without_a_table_are_refused(tmp_path, pack):
    """The table sits under a later heading with no anchor. No rows and no word about it would read as no members."""
    root = tmp_path / "pack"
    shutil.copytree(O.FIX / "sources", root / "sources")
    src = root / "sources/dekc/tables/registration.md"
    src.write_text(src.read_text().replace("| registration_id |", "## Data\n\n| registration_id |"))
    sha = hashlib.sha256(src.read_bytes()).hexdigest()
    scope = json.loads((O.CON / "evidence-scope.json").read_text())
    for x in [*pack["entries"], *scope["grants"]]:
        if x["relative_path"] == "dekc/tables/registration.md" and x["root"] == "sources":
            x["revision"] = sha
            if "sha256" in x:
                x["sha256"] = sha
    out = ingest(pack, root, EvidenceScope.from_json(scope))
    assert {"entry_id": "registration-rows", "reason": "no-table"}.items() <= next(r for r in out["refusals"] if r["entry_id"] == "registration-rows").items()
    assert out["rows"] == {}


@pytest.mark.parametrize("predicate,obj", [
    ("allowedStatus", {"id": "registered", "value": ["registered", "withdrawn"]}), ("label", {"value": "a", "note": "b"}),
    ("label", {"value": 3}), ("transition", {"value": {"from": "a", "to": "b"}}),
    ("minCount", {"value": True}), ("conceptOf", {"id": "<!-- x"}), ("conceptOf", {"id": "A", "via": "B"})])
def test_a_value_that_the_document_would_not_show_in_full_is_invalid(predicate, obj):
    from core.ingest import valid_object
    assert not valid_object(predicate, obj)


@pytest.mark.parametrize("change", [lambda s: s[0].update(id="<!-- x"), lambda s: s.append(dict(s[0], kind="rule"))])
def test_a_record_id_must_be_plain_and_used_once(change):
    from core.ingest import InvalidClaims, check_reviewable, ingest
    m = load_json(O.FIX / "manifest.json")
    change(m["subjects"])
    with pytest.raises(InvalidClaims):
        check_reviewable(ingest(m, O.FIX, O.scope()))


def test_a_disposition_must_keep_a_value():
    from core.ingest import ingest
    from core.snapshot import DispositionError, build_records
    cand = ingest(load_json(O.FIX / "manifest.json"), O.FIX, O.scope())
    d = load_json(O.FIX / "review" / "dispositions.json")["dispositions"]
    d[0] = {**d[0], "credited": [], "excluded": d[0]["credited"] + d[0]["excluded"]}
    with pytest.raises(DispositionError):
        build_records(cand, d)


@pytest.mark.parametrize("statuses,yes,no", [
    (["registered", "on.leave"], ["registered", "on.leave"], ["onXleave", "registered|on"]),
    (["registered", "C++"], ["C++"], ["CCC", "C"]), (["a|b", "(c)"], ["a|b", "(c)"], ["a", "b", "c"]),
    (["back\\slash", "[x]"], ["back\\slash", "[x]"], ["x", "backslash"])])
def test_the_exported_shape_accepts_exactly_the_approved_statuses(statuses, yes, no, tmp_path):
    import pyshacl
    import rdflib
    from core.snapshot import seal
    from exports.export import export
    m = load_json(O.FIX / "manifest.json")
    for e in m["entries"]:
        for a in e["assertions"]:
            if a["predicate"] == "allowedStatus" and a["subject"] == ADVISING:
                a["object"] = {"value": statuses}
    cand = ingest(m, O.FIX, O.scope())
    left = {g["id"] for g in cand["conflicts"]}
    recs = build_records(cand, [d for d in load_json(O.FIX / "review" / "dispositions.json")["dispositions"] if d["conflict_group"] in left])
    export(seal(cand, recs, O.scope(), {"review/ontology.md": render(recs).encode()}), True, tmp_path / "out", O.prof())
    sh = rdflib.Namespace("http://www.w3.org/ns/shacl#")
    shapes = rdflib.Graph().parse(tmp_path / "out" / "shapes.ttl")
    shape = next(s for s in shapes.subjects(sh.property) if ADVISING in str(s))
    path = next(shapes.value(p, sh.path) for p in shapes.objects(shape, sh.property) if shapes.value(p, sh.pattern))
    focus = rdflib.URIRef("https://example.org/r")
    shapes.add((shape, sh.targetNode, focus))
    for status, ok in [*((x, True) for x in yes), *((x, False) for x in no)]:
        data = rdflib.Graph()
        data.add((focus, path, rdflib.Literal(status)))
        assert pyshacl.validate(data, shacl_graph=shapes)[0] is ok, status


def test_spaces_that_would_not_show_are_written_out(pack):
    add(pack, "roster-path", ADVISING, "alias", {"value": "on  leave"})
    text = block(render(records(pack)), ADVISING)
    assert "; on leave" not in text and text.count("u0020") == 1


def test_a_source_field_cannot_start_its_own_markdown(pack):
    recs = records(pack)
    for r in recs:
        for c in r["claims"]:
            c["pin"] = {**c["pin"], "family": "x\n# Fake", "anchor": "a`\n# Fake", "revision": "r\n# Fake"}
    assert "\n# Fake" not in render(recs)
