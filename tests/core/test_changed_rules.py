"""Rules that change over time. The expected answers in fixtures/changed-rules were written by hand before the code."""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "tests")]

from conformance import outputs as O  # noqa: E402
from git_project import commit_list  # noqa: E402
from core import cli  # noqa: E402
from core.ingest import InvalidClaims, check_reviewable, ingest  # noqa: E402
from core.members import count  # noqa: E402
from core.period import period  # noqa: E402
from core.resolve import resolve  # noqa: E402
from core.snapshot import DispositionError, build_records, seal  # noqa: E402
from core.sources import EvidenceScope, MalformedTable, source_date, table  # noqa: E402
from exports.export import ExportRefused, export, parse_file  # noqa: E402
from exports.terms import DCT, IRI, Lit  # noqa: E402
from views.mermaid import RendererMissing, render_svg, renderer  # noqa: E402
from views.render import mermaid_blocks, render  # noqa: E402

FIX = ROOT / "fixtures" / "changed-rules" / "v1"
EXPECTED = json.loads((FIX / "expected.json").read_text())
spec = importlib.util.spec_from_file_location("gym_pack", FIX / "pack.py")
gym = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gym)
ID = gym.ID


@pytest.fixture
def pack():
    return gym.build()


def entry(manifest, name):
    return next(e for e in manifest["entries"] if e["entry_id"] == name)["assertions"]


def claim(name, predicate, value):
    return {"subject": ID[name], "predicate": predicate, "basis": "observed",
            "object": {"id": ID[value[1:]]} if str(value).startswith("@") else {"value": value}}


def without(manifest, name, *predicates):
    for e in manifest["entries"]:
        e["assertions"] = [a for a in e["assertions"] if a["subject"] != ID[name] or a["predicate"] not in predicates]


def candidates(pack, root=FIX):
    return ingest(pack[0], root, EvidenceScope.from_json(pack[1]))


def sealed(pack, settle=True):
    cand = candidates(pack)
    check_reviewable(cand)
    disp = []
    for g in cand["conflicts"] if settle else []:
        keep = [c["id"] for c in cand["claims"] if c["id"] in g["claims"] and c["pin"]["relative_path"] == "lockers-a.md"]
        disp.append({"subject": g["subject"], "conflict_group": g["id"], "predicate": g["predicate"], "credited": keep,
                     "excluded": sorted(set(g["claims"]) - set(keep)), "rationale": "The decision is the policy."})
    recs = build_records(cand, disp)
    return seal(cand, recs, EvidenceScope.from_json(pack[1]), {"review/ontology.md": render(recs).encode()})


def ask(snap, purpose, as_of, term="active member"):
    return resolve(snap, term, purpose, as_of, approved=True, rows=snap["rows"]["membership-rows"]["rows"])


def block(doc, name):
    return doc.split(f"- ID: `{ID[name]}`")[1].split("\n#")[0]


@pytest.mark.parametrize("case", EXPECTED["resolve"], ids=lambda c: f"{c['purpose']}-{c['as_of']}")
def test_answers_match_the_expected_ones(pack, case):
    got = ask(sealed(pack), case["purpose"], case["as_of"])
    assert (got["result"], got.get("reason")) == (case["result"], case.get("reason"))
    assert got.get("rule") == (ID[case["rule"]] if "rule" in case else None)
    assert got.get("members") == case.get("members")
    assert got.get("period") == case.get("period")
    if "scopes" in case:
        assert [s["rule"] for s in got["scopes"]] == [ID[n] for n in case["scopes"]]


def test_the_document_shows_a_change_as_one_entry(pack):
    doc = render(sealed(pack, settle=False)["manifest"]["records"])
    changed = doc.split("## Changed rules")[1].split("## Conflicts")[0]
    assert re.findall(r"\| ID \| `(\w+)` \| `(\w+)` \|", changed) == [(ID[old], ID[new]) for new, old in EXPECTED["changes"]]
    assert re.findall(r"^- `cg_\w+` on .*\(`(\w+)`\), .* \((\w+)\)", doc, re.M) == [(ID[n], p) for n, p in EXPECTED["conflicts"]]
    first = changed.split("### ")[1]
    assert "| Allowed status | active, paused [S" in first and "| 2026-01-01 [S" in first and "| 2026-07-01 [S" in first
    assert "The same in both: Other name, Purpose, Applies to, Status column, Counted once by." in first
    assert "the sources do not settle when the new version starts" in changed.split("### ")[2] and "do not settle" not in first.split("| Valid to")[0]
    for name, text in EXPECTED["ends"].items():
        assert f"- Valid to: {text}" in block(doc, name), name
    for name, text in EXPECTED["source_dates"].items():
        line = next(x for x in doc.split("## Sources")[1].splitlines() if f"file `{name}`" in x)
        assert line.endswith(f"dated {text}" if text != "not stated" else "date not stated")


def test_no_end_date_appears_that_is_not_stated_or_marked(pack):
    doc = render(sealed(pack)["manifest"]["records"])
    lines = [x for x in doc.splitlines() if "2026-06-30" in x]
    assert lines and all("2026-06-30 (worked out" in x for x in lines)


def test_a_worked_out_end_shows_that_its_start_is_inferred(pack):
    for a in entry(pack[0], "report-change"):
        if a["predicate"] == "validFrom":
            a["basis"] = "inferred"
    doc = render(sealed(pack)["manifest"]["records"])
    assert "2026-06-30 (worked out: the day before Report members, second version starts [S6 inferred])" in block(doc, "REPORT_OLD")
    assert "- Replaced by: Report members, second version [S6]\n" in block(doc, "REPORT_OLD")


def test_the_diagram_shows_the_change_and_renders(pack):
    doc = render(sealed(pack)["manifest"]["records"])
    assert f"n_{ID['REPORT_NEW']} ..> n_{ID['REPORT_OLD']} : replaces" in doc
    try:
        renderer()
    except RendererMissing:
        pytest.skip("no Mermaid renderer")
    assert len(render_svg(mermaid_blocks(doc))) == 2


def test_the_files_carry_the_change_and_never_state_a_worked_out_date(pack, tmp_path):
    snap, prof = sealed(pack), O.prof()
    summary = export(snap, True, tmp_path / "out", prof)
    assert summary["verdict"] == "ok"
    members = {r["rule"]: (r["as_of"], r["members"]) for r in summary["fidelity"]["rules"]}
    assert members[ID["REPORT_OLD"]] == ("2026-06-30", ["M1", "M2"]) and members[ID["NEWS_NEW"]] == (None, None)
    onto = parse_file(tmp_path / "out/ontology.ttl")
    assert {(s, o) for s, p, o in onto if p == IRI(DCT + "replaces")} == {(prof.iri(ID[a]), prof.iri(ID[b])) for a, b in EXPECTED["changes"]}
    facts = {}
    for s, p, o in onto:
        if p.startswith(prof.vocab) and p.removeprefix(prof.vocab) in ("validFrom", "validTo", "validToWorkedOut", "openEnded", "notStated"):
            facts.setdefault(s.removeprefix(prof.ns), set()).add((p.removeprefix(prof.vocab), o.value))
    assert facts == {
        ID["REPORT_OLD"]: {("validFrom", "2026-01-01"), ("validToWorkedOut", "2026-06-30")},
        ID["REPORT_NEW"]: {("validFrom", "2026-07-01"), ("openEnded", "true")},
        ID["NEWS_OLD"]: {("validFrom", "2026-02-01"), ("notStated", "validTo")},
        ID["NEWS_NEW"]: {("notStated", "validFrom"), ("openEnded", "true")},
        ID["LOCKER"]: {("validFrom", "2026-03-01"), ("validTo", "2026-12-31")}}


@pytest.mark.parametrize("name,predicate,change,want", [
    ("link lost", DCT + "replaces", None, "refuse:replaces"),
    ("worked-out date changed", "validToWorkedOut", "2026-07-31", "refuse:period"),
    ("worked-out date lost", "validToWorkedOut", None, "refuse:period"),
])
def test_an_export_that_loses_the_change_is_refused(pack, tmp_path, name, predicate, change, want):
    prof = O.prof()
    pred = IRI(predicate if predicate.startswith("http") else prof.vocab + predicate)

    def mutate(graphs):
        return {f: [(s, p, Lit(change, o.datatype) if p == pred else o) for s, p, o in ts if p != pred or change] for f, ts in graphs.items()}
    with pytest.raises(ExportRefused) as e:
        export(sealed(pack), True, tmp_path / "out", prof, mutate=mutate)
    assert e.value.code == want


def test_a_newer_source_alone_does_not_replace_anything(pack):
    without(pack[0], "REPORT_NEW", "replaces")
    snap = sealed(pack)
    doc = render(snap["manifest"]["records"])
    assert len(re.findall(r"^### .* replaces ", doc, re.M)) == 1 and "worked out" not in doc
    got = ask(snap, "monthly-report", "2026-08-01")
    assert (got["result"], got["reason"]) == ("clarify", "ambiguous")


def test_two_versions_that_overlap_are_not_settled_by_the_plugin(pack):
    entry(pack[0], "report-rule").append(claim("REPORT_OLD", "validTo", "2026-08-31"))
    snap = sealed(pack)
    assert "both apply for a time" in render(snap["manifest"]["records"])
    assert ask(snap, "monthly-report", "2026-08-01")["reason"] == "ambiguous"
    assert ask(snap, "monthly-report", "2026-09-01")["rule"] == ID["REPORT_NEW"]


def test_a_new_version_that_starts_first_gives_no_end(pack):
    for a in entry(pack[0], "report-change"):
        if a["predicate"] == "validFrom":
            a["object"]["value"] = "2026-01-01"
    snap = sealed(pack)
    old = next(r for r in snap["manifest"]["records"] if r["id"] == ID["REPORT_OLD"])
    assert period(old, snap["manifest"]["records"]).end_basis == "unknown"
    assert "the new version does not start after the old one" in render(snap["manifest"]["records"])
    assert ask(snap, "monthly-report", "2026-08-01")["reason"] == "period-not-stated"


def test_a_conflict_about_the_start_gives_no_worked_out_end(pack):
    entry(pack[0], "locker-desk").append(claim("REPORT_NEW", "validFrom", "2026-08-01"))
    doc = render(sealed(pack, settle=False)["manifest"]["records"])
    assert "worked out" not in doc and "- Valid from: CONFLICT: " in block(doc, "REPORT_NEW")


def assert_exports_without_a_list(snap, tmp_path, missing):
    """The files hold the rules, not the members, so they are still delivered. The report says why it has no list."""
    summary = export(snap, True, tmp_path / "out", O.prof())
    rule = next(r for r in summary["fidelity"]["rules"] if r["rule"] == ID["REPORT_OLD"])
    assert summary["verdict"] == "ok" and rule["members"] is None and rule["members_not_determined"] == missing


def set_value(pack, entry_name, predicate, value, basis="observed"):
    for a in entry(pack[0], entry_name):
        if a["predicate"] == predicate:
            a["object"], a["basis"] = {"value": value}, basis


def rules_of(got):
    return [got["rule"]] if "rule" in got else [s["rule"] for s in got["scopes"]]


THIRD = ID["REPORT_NEW"][:-1] + "C"


@pytest.mark.parametrize("variant", EXPECTED["variants"], ids=lambda v: v["name"])
def test_variants_match_the_expected_answers(pack, variant, monkeypatch):
    monkeypatch.setitem(ID, "THIRD", THIRD)
    claims = entry(pack[0], "report-change")
    if any(name == "THIRD" for name, *_ in variant["add"]):
        pack[0]["subjects"].append({**next(s for s in pack[0]["subjects"] if s["id"] == ID["REPORT_NEW"]), "id": THIRD})
        claims += [{**a, "subject": THIRD} for a in claims if a["subject"] == ID["REPORT_NEW"] and a["predicate"] not in ("replaces", "validFrom")]
    for name, predicate in variant.get("remove", []):
        without(pack[0], name, predicate)
    entry(pack[0], "report-change").extend(claim(*c) for c in variant["add"])
    snap = sealed(pack)
    for case in variant["resolve"]:
        got = ask(snap, case["purpose"], case["as_of"], case.get("term", "active member"))
        assert (got["result"], got.get("reason")) == (case["result"], case.get("reason")), case
        assert got.get("rule") == ID.get(case.get("rule")), case
        if "scopes" in case:
            assert rules_of(got) == [ID[n] for n in case["scopes"]], case


def test_no_rule_in_effect_shows_a_date_that_is_not_stated(pack):
    set_value(pack, "report-change", "alias", "counted member")
    set_value(pack, "report-change", "validFrom", "2026-07-01", "inferred")
    got = ask(sealed(pack), "monthly-report", "2026-08-01")
    assert got["reason"] == "no-rule-in-effect"
    assert [(r["valid_to"], r["valid_to_basis"]) for r in got["scopes"]] == [("2026-06-30", "worked-out-from-inferred")]


@pytest.mark.parametrize("predicate,value", [("alias", "counted member"), ("purpose", "yearly-report")])
def test_a_replaced_rule_does_not_answer_in_silence(pack, predicate, value):
    entry(pack[0], "report-rule").append(claim("REPORT_OLD", "validTo", "2026-08-31"))
    set_value(pack, "report-change", predicate, value)
    snap = sealed(pack)
    assert rules_of(ask(snap, "monthly-report", "2026-06-30")) == [ID["REPORT_OLD"]]
    got = ask(snap, "monthly-report", "2026-08-01")
    assert got["reason"] == "ambiguous" and rules_of(got) == [ID["REPORT_OLD"], ID["REPORT_NEW"]]
    got = ask(snap, "monthly-report", "2026-09-01")
    assert got["reason"] == "no-rule-in-effect" and [r["rule"] for r in got["replaced_by"]] == [ID["REPORT_NEW"]]
    assert "replaced_by" not in ask(snap, "monthly-report", "2025-01-01")


def test_a_rule_without_a_purpose_is_a_question(pack):
    without(pack[0], "REPORT_NEW", "purpose", "replaces")
    snap = sealed(pack)
    got = ask(snap, "monthly-report", "2026-08-01")
    assert got["reason"] == "purpose-not-stated" and rules_of(got) == [ID["REPORT_OLD"], ID["REPORT_NEW"]]
    assert rules_of(ask(snap, "monthly-report", "2026-06-30")) == [ID["REPORT_OLD"]]


def test_an_inferred_date_is_marked_everywhere(pack, tmp_path):
    entry(pack[0], "report-rule").append({**claim("REPORT_OLD", "validTo", "2026-06-15"), "basis": "inferred"})
    entry(pack[0], "newsletter-change").append({**claim("NEWS_NEW", "validFrom", "2026-04-01"), "basis": "inferred"})
    snap = sealed(pack)
    doc = render(snap["manifest"]["records"])
    assert "| 2026-01-01 | 2026-06-15 (inferred) |" in doc and "| 2026-02-01 | 2026-03-31 (worked out from an inferred claim) |" in doc
    assert "| 2026-04-01 (inferred) | open |" in doc
    assert ask(snap, "monthly-report", "2026-06-01")["period"] == {"valid_from": "2026-01-01", "valid_to": "2026-06-15", "valid_to_basis": "inferred"}
    assert ask(snap, "newsletter", "2026-03-01")["period"]["valid_to_basis"] == "worked-out-from-inferred"
    assert ask(snap, "newsletter", "2026-05-01")["period"]["valid_from_basis"] == "inferred"
    prof = O.prof()
    export(snap, True, tmp_path / "out", prof)
    for f, end in (("ontology.ttl", ""), ("shapes.ttl", "/shape")):
        got = {(s, o.value) for s, p, o in parse_file(tmp_path / "out" / f) if p == prof.vocab + "inferred"}
        assert got == {(prof.iri(ID["REPORT_OLD"]) + end, "validTo"), (prof.iri(ID["NEWS_OLD"]) + end, "validToWorkedOut"), (prof.iri(ID["NEWS_NEW"]) + end, "validFrom")}


def test_a_date_that_one_source_states_is_not_inferred(pack):
    entry(pack[0], "report-change").append({**claim("REPORT_OLD", "validFrom", "2026-01-01"), "basis": "inferred"})
    assert "| 2026-01-01 | 2026-06-30 (worked out) |" in render(sealed(pack)["manifest"]["records"])


def test_a_disposition_credits_one_value(pack):
    entry(pack[0], "locker-desk").append(claim("REPORT_NEW", "validFrom", "2026-08-01"))
    cand = candidates(pack)
    disp = [{"subject": g["subject"], "conflict_group": g["id"], "predicate": g["predicate"], "credited": g["claims"], "excluded": [],
             "rationale": "Both."} for g in cand["conflicts"]]
    with pytest.raises(DispositionError, match="credit one value"):
        build_records(cand, disp)


@pytest.mark.parametrize("change,missing", [
    (lambda m: without(m, "EFFECTIVE", "field"), "date column"),
    (lambda m: (without(m, "EFFECTIVE", "datatype"), entry(m, "report-rule").append(claim("EFFECTIVE", "datatype", "xsd:dateTime"))), "date column"),
    (lambda m: (without(m, "STATUS", "datatype"), entry(m, "report-rule").append(claim("STATUS", "datatype", "xsd:date"))), "which date column counts"),
])
def test_an_unclear_date_column_gives_no_list(pack, tmp_path, change, missing):
    change(pack[0])
    snap = sealed(pack)
    got = ask(snap, "monthly-report", "2026-07-01")
    assert got["members_not_determined"] == [missing] and "members" not in got
    assert_exports_without_a_list(snap, tmp_path, [missing])


def set_datatype(value):
    return lambda m: (without(m, "EFFECTIVE", "datatype"), entry(m, "report-rule").append(claim("EFFECTIVE", "datatype", value)))


def set_field(name, value):
    return lambda m: (without(m, name, "field"), entry(m, "report-rule").append(claim(name, "field", value)))


@pytest.mark.parametrize("change,missing", [
    *((set_datatype(t), ["column type"]) for t in ("date", "timestamp", "datetime2", "xsd:gYear")),
    (set_datatype("xsd:string"), ["date column"]),
    (lambda m: without(m, "EFFECTIVE", "domain"), ["date column"]),
    (set_field("STATUS", "membership.state"), ["statusBy column in the table"]),
    (set_field("MEMBER_ID", "membership.id"), ["distinctBy column in the table"]),
    (set_field("EFFECTIVE", "membership.start"), ["date column in the table"]),
])
def test_claims_that_do_not_fit_the_table_give_no_list(pack, tmp_path, change, missing):
    change(pack[0])
    snap = sealed(pack)
    got = ask(snap, "monthly-report", "2026-07-01")
    assert got["members_not_determined"] == missing and "members" not in got
    assert_exports_without_a_list(snap, tmp_path, missing)


def test_a_column_without_a_type_gives_no_list_and_no_files(pack, tmp_path):
    without(pack[0], "EFFECTIVE", "datatype")
    snap = sealed(pack)
    assert ask(snap, "monthly-report", "2026-07-01")["members_not_determined"] == ["column type"]
    with pytest.raises(ExportRefused) as e:  # the files need the type of each column
        export(snap, True, tmp_path / "out", O.prof())
    assert e.value.detail == {"incomplete": [{"record": ID["EFFECTIVE"], "missing": ["datatype"]}]}


def test_only_a_row_that_counts_needs_its_date_and_key(pack):
    snap = sealed(pack)
    rows = snap["rows"]["membership-rows"]["rows"]
    active, closed = (next(r for r in rows if r["status"] == s) for s in ("active", "closed"))
    closed.update(effective_date="", member_id="")
    assert ask(snap, "monthly-report", "2026-07-01")["members"] == ["M1"]
    active.update(effective_date="")
    assert ask(snap, "monthly-report", "2026-07-01")["members_not_determined"] == ["date value missing in at least one row that counts"]
    active.update(effective_date="2026-01-05", member_id="")
    assert ask(snap, "monthly-report", "2026-07-01")["members_not_determined"] == ["distinctBy value missing in at least one row that counts"]


def test_a_later_row_without_a_key_does_not_stop_an_earlier_date(pack):
    snap = sealed(pack)
    next(r for r in snap["rows"]["membership-rows"]["rows"] if r["member_id"] == "M3").update(member_id="")
    assert ask(snap, "monthly-report", "2026-07-01")["members"] == ["M1"]
    assert ask(snap, "monthly-report", "2026-07-10")["members_not_determined"] == ["distinctBy value missing in at least one row that counts"]


@pytest.mark.parametrize("status,missing", [
    ("", "statusBy value missing in at least one row"), (None, "statusBy value missing in at least one row"),
    ("**active**", "statusBy value with the spelling of the rule"), ("`Active`", "statusBy value with the spelling of the rule"),
    ("Active", "statusBy value with the spelling of the rule"), ("active ", "statusBy value with the spelling of the rule"),
])
def test_an_unclear_status_gives_no_list(pack, status, missing):
    snap = sealed(pack)
    row = snap["rows"]["membership-rows"]["rows"][0]
    row.update(status=status) if status is not None else row.pop("status")
    assert ask(snap, "monthly-report", "2026-07-01")["members_not_determined"] == [missing]


@pytest.mark.parametrize("name", ["xsd:unsignedByte", "xsd:unsignedShort", "http://www.w3.org/2001/XMLSchema#string"])
def test_a_valid_type_does_not_stop_the_list(pack, name):
    entry(pack[0], "report-rule").extend([{**claim("STATUS", p, v), "subject": ID["STATUS"][:-1] + "D"} for p, v in (
        ("label", "visits"), ("field", "membership.visits"), ("datatype", name), ("domain", "@MEMBERSHIP"))])
    pack[0]["subjects"].append({**next(s for s in pack[0]["subjects"] if s["id"] == ID["STATUS"]), "id": ID["STATUS"][:-1] + "D"})
    assert ask(sealed(pack), "monthly-report", "2026-07-01")["members"] == ["M1"]


def test_a_full_type_address_for_a_date_is_a_date(pack):
    set_datatype("http://www.w3.org/2001/XMLSchema#date")(pack[0])
    got = ask(sealed(pack), "monthly-report", "2026-07-01")
    assert (got["members"], got["members_dated_by"]) == (["M1"], "effective_date")


def test_the_answer_names_its_date_column_and_the_others(pack):
    snap = sealed(pack)
    got = ask(snap, "monthly-report", "2026-07-01")
    assert got["members_dated_by"] == "effective_date" and "other_date_columns" not in got
    for r in snap["rows"]["membership-rows"]["rows"]:
        r["end_date"] = "2026-03-01"
    assert ask(snap, "monthly-report", "2026-07-01")["other_date_columns"] == ["end_date"]


def count_for(snap, name, tables):
    records = snap["manifest"]["records"]
    return count(next(r for r in records if r["id"] == ID[name]), records, [t if "rows" in t else {"rows": t} for t in tables], date(2026, 7, 1))


def test_each_rule_uses_the_table_with_its_columns(pack):
    snap = sealed(pack)
    own = snap["rows"]["membership-rows"]["rows"]
    other = [{"payment_id": "P1", "state": "open"}]
    assert count_for(snap, "REPORT_NEW", [other, own])["members"] == ["M1"]
    assert count_for(snap, "REPORT_NEW", [own, own])["needs"] == ["which table counts"]
    assert count_for(snap, "REPORT_NEW", [other, other])["needs"] == ["table with the claimed columns"]
    assert count_for(snap, "REPORT_NEW", [])["needs"] == ["table"]


def add_class(pack, source, only=None):
    """A second class with columns of the same names, claimed in the same file. `only` keeps some of its columns."""
    new = {n: ID[n].replace("C", "D") for n in only or ("MEMBERSHIP", "STATUS", "MEMBER_ID", "EFFECTIVE")}
    new.setdefault("MEMBERSHIP", ID["MEMBERSHIP"].replace("C", "D"))
    ids = {ID[n]: i for n, i in new.items()}
    for s in list(pack[0]["subjects"]):
        if s["id"] in ids:
            pack[0]["subjects"].append({**s, "id": ids[s["id"]]})
    for e in pack[0]["entries"]:
        for a in list(e["assertions"]):
            if a["subject"] in ids:
                obj = {**a["object"]}
                if "id" in obj:
                    obj["id"] = ids.get(obj["id"], obj["id"])
                if a["predicate"] == "field":
                    obj["value"] = obj["value"].replace("membership.", source)
                e["assertions"].append({**a, "subject": ids[a["subject"]], "object": obj})


@pytest.mark.parametrize("source,only,want", [
    ("payment.", None, None), ("", None, None), ("payment.", ("STATUS",), None), ("membership.", None, ["M1"])])
def test_a_table_that_can_be_another_classes_gives_no_list(pack, source, only, want):
    """The other class has no rule of its own. Its columns are in its own source, in none that is named, or in the same one."""
    add_class(pack, source, only)
    snap = sealed(pack)
    got = count_for(snap, "REPORT_NEW", [snap["rows"]["membership-rows"]])
    assert got.get("members") == want and got.get("needs") == (None if want else ["which table counts"])


def test_the_file_that_names_the_columns_settles_whose_table_it_is(pack):
    snap = sealed(pack)
    own = snap["rows"]["membership-rows"]
    far = {"rows": [{**r, "status": "active"} for r in own["rows"]], "pin": {"relative_path": "payment.md"}}
    header_only = {"rows": [], "pin": {"relative_path": "payment.md"}}
    for tables in ([own, far], [far, own], [header_only, own]):
        assert count_for(snap, "REPORT_NEW", tables)["members"] == ["M1"]
    assert count_for(snap, "REPORT_NEW", [own, {**far, "pin": own["pin"]}])["needs"] == ["which table counts"]
    assert count_for(snap, "REPORT_NEW", [{**header_only, "pin": own["pin"]}, far])["needs"] == ["which table counts"]
    assert count_for(snap, "REPORT_NEW", [header_only])["needs"] == ["rows in the table"]


def test_a_pack_with_two_tables_works_from_the_command_line(pack, monkeypatch, tmp_path, capsys):
    snap = sealed(pack)
    snap["rows"] = {"a-other": {"rows": [{"payment_id": "P1", "state": "open"}]}, **snap["rows"]}
    monkeypatch.setattr(cli.Store, "answer", lambda self, digest: (snap, {"kind": "test"}, []))
    cli.main(["resolve", "--state", str(tmp_path), "--term", "active member", "--purpose", "monthly-report", "--as-of", "2026-07-01"])
    assert json.loads(capsys.readouterr().out)["members"] == ["M1"]
    assert export(snap, True, tmp_path / "out", O.prof())["fidelity"]["rules"][0]["members"] == ["M1", "M2"]


def test_a_pipe_inside_a_cell_does_not_move_the_others():
    text = "| id | name | status | note |\n|---|---|---|---|\n| 1 | Smith \\| Co | active ||\n| 2 | x | closed | y \\| |\n"
    assert table(text) == [{"id": "1", "name": "Smith | Co", "status": "active", "note": ""}, {"id": "2", "name": "x", "status": "closed", "note": "y |"}]


@pytest.mark.parametrize("rows", [
    "| 1 | active | x |", "| 1 |", "1 | active |", "| 1 | active |\n2 | active", "| 1 | a|ctive |", "| 1 | active |\n\n| 2 | active |",
    "| 1 | active |\nA note right below the table."])
def test_a_table_that_needs_a_guess_is_refused(rows):
    with pytest.raises(MalformedTable):
        table("| id | status |\n|---|---|\n" + rows)


def test_two_columns_with_one_name_are_refused():
    with pytest.raises(MalformedTable):
        table("| id | status | status |\n|---|---|---|\n| 1 | active | closed |")


@pytest.mark.parametrize("after", ["", "\n---", "\n[1]: x.md", "\n\nA note.", "\n## Next", "\n\n| other |\n|---|\n| x |", "\n```\n| x |\n```"])
def test_a_good_table_is_read(after):
    assert table("| id | status |\n|:--|--:|\n| 1 | active |\n| 2 | a\\\\ |" + after) == [{"id": "1", "status": "active"}, {"id": "2", "status": "a\\\\"}]


def test_a_malformed_table_is_refused_by_name(pack, tmp_path):
    root = tmp_path / "pack"
    shutil.copytree(FIX, root)
    f = root / "sources" / "membership.md"
    f.write_text(f.read_text().replace("| M1 |", "| M1 | extra |"))
    manifest, scope = gym.build(root)
    cand = candidates((manifest, scope), root)
    assert [r["reason"] for r in cand["refusals"]] == ["malformed-table"] and cand["rows"] == {}


@pytest.mark.parametrize("status", ["active-", "active ✅", "in-active"])
def test_another_status_is_not_a_spelling_of_the_rules_one(pack, status):
    snap = sealed(pack)
    snap["rows"]["membership-rows"]["rows"][-1].update(status=status)
    assert ask(snap, "monthly-report", "2026-07-01")["members"] == ["M1"]


def test_one_member_with_two_spellings_gives_no_list(pack):
    snap = sealed(pack)
    rows = snap["rows"]["membership-rows"]["rows"]
    rows.append({**rows[0], "member_id": "**M1**"})
    assert ask(snap, "monthly-report", "2026-07-01")["members_not_determined"] == ["distinctBy value with one spelling for each member"]


def test_the_answer_names_its_table_and_the_others_that_fit(pack):
    snap = sealed(pack)
    own = snap["rows"]["membership-rows"]
    last_year = {**own, "pin": {**own["pin"], "relative_path": "members-2025.md"}}

    def answer(tables):
        return resolve(snap, "active member", "monthly-report", "2026-07-01", approved=True, tables=tables)
    assert answer([own])["members_from"] == "membership.md#membership-rows" and "other_tables_that_fit" not in answer([own])
    got = answer([last_year, own])
    assert (got["members_from"], got["other_tables_that_fit"]) == ("membership.md#membership-rows", ["members-2025.md#membership-rows"])


def test_without_a_table_the_answer_says_so(pack):
    snap = sealed(pack)
    got = resolve(snap, "active member", "monthly-report", "2026-07-01", approved=True, tables=[])
    assert got["members_not_determined"] == ["table"]


def test_the_answer_names_the_statuses_it_does_not_count(pack):
    assert ask(sealed(pack), "monthly-report", "2026-07-01")["statuses_not_counted"] == ["closed", "paused"]


def test_two_properties_for_one_date_column_are_one_date(pack, tmp_path):
    ident = ID["EFFECTIVE"].replace("C", "D")
    pack[0]["subjects"].append({**next(s for s in pack[0]["subjects"] if s["id"] == ID["EFFECTIVE"]), "id": ident})
    for e in pack[0]["entries"]:
        e["assertions"] += [{**a, "subject": ident} for a in e["assertions"] if a["subject"] == ID["EFFECTIVE"]]
    snap = sealed(pack)
    assert ask(snap, "monthly-report", "2026-07-01")["members"] == ["M1"]
    assert export(snap, True, tmp_path / "out", O.prof())["verdict"] == "ok"


def test_a_wrong_status_column_in_the_files_is_refused_without_a_list(pack, tmp_path):
    snap, prof = sealed(pack), O.prof()
    snap["rows"] = {}
    wrong = {"membership.status": "membership.member_id"}
    with pytest.raises(ExportRefused) as e:
        export(snap, True, tmp_path / "out", prof, mutate=lambda g: {
            f: [(s, p, Lit(wrong.get(o.value, o.value)) if p == prof.vocab + "field" else o) for s, p, o in ts] for f, ts in g.items()})
    assert e.value.code == "fail:status-field"


def test_a_question_lists_each_linked_rule(pack):
    """The second rule replaces the first and the locker rule, and all three overlap. The question uses the first one's name."""
    entry(pack[0], "report-rule").append(claim("REPORT_OLD", "validTo", "2026-12-31"))
    entry(pack[0], "report-change").append(claim("REPORT_NEW", "replaces", "@LOCKER"))
    set_value(pack, "report-change", "alias", "counted member")
    set_value(pack, "locker-rule", "alias", "locker member")
    got = ask(sealed(pack), "monthly-report", "2026-08-01")
    assert got["reason"] == "ambiguous" and rules_of(got) == [ID["REPORT_OLD"], ID["REPORT_NEW"], ID["LOCKER"]]


def test_a_table_without_dates_still_gives_a_list(pack):
    without(pack[0], "EFFECTIVE", "label", "field", "datatype", "domain")
    snap = sealed(pack)
    for r in snap["rows"]["membership-rows"]["rows"]:
        del r["effective_date"]
    assert ask(snap, "monthly-report", "2026-07-01")["members"] == ["M1", "M3"]


def test_the_new_name_before_it_starts_names_the_older_rule(pack):
    set_value(pack, "report-change", "alias", "counted member")
    got = ask(sealed(pack), "monthly-report", "2026-05-01", "counted member")
    assert got["reason"] == "no-rule-in-effect" and [r["rule"] for r in got["replaces"]] == [ID["REPORT_OLD"]]
    assert "replaced_by" not in got


def test_no_rule_in_effect_lists_only_the_dates_that_decide(pack):
    set_value(pack, "report-change", "alias", "counted member")
    snap = sealed(pack)
    assert "scopes" not in ask(snap, "monthly-report", "2025-01-01")  # a source states the start
    assert "scopes" in ask(snap, "monthly-report", "2026-08-01")  # the end is worked out


def test_a_relation_without_a_range_is_named(pack, tmp_path):
    ident = ID["STATUS"][:-1] + "D"
    pack[0]["subjects"].append({**next(s for s in pack[0]["subjects"] if s["id"] == ID["STATUS"]), "id": ident, "kind": "object"})
    entry(pack[0], "report-rule").extend({"subject": ident, "predicate": p, "basis": "observed", "object": o}
                                         for p, o in (("label", {"value": "belongs to"}), ("domain", {"id": ID["MEMBERSHIP"]})))
    with pytest.raises(ExportRefused) as e:
        export(sealed(pack), True, tmp_path / "out", O.prof())
    assert (e.value.code, e.value.detail) == ("refuse:incomplete", {"incomplete": [{"record": ident, "missing": ["range"]}]})


def test_wrong_links_and_dates_in_the_files_are_refused(pack, tmp_path):
    prof = O.prof()
    link = (prof.iri(ID["LOCKER"]), IRI(DCT + "replaces"), prof.iri(ID["REPORT_OLD"]))
    start = IRI(prof.vocab + "validFrom")

    def verdict(mutate):
        with pytest.raises(ExportRefused) as e:
            export(sealed(pack), True, tmp_path / "out", prof, mutate=mutate)
        return e.value.code
    assert verdict(lambda g: {**g, "ontology.ttl": [*g["ontology.ttl"], link]}) == "fail:replaces"
    assert verdict(lambda g: {**g, "shapes.ttl": [*g["shapes.ttl"], *(t for t in g["ontology.ttl"] if t[1] == DCT + "replaces")]}) == "fail:replaces"
    assert verdict(lambda g: {f: [(s, p, Lit(o.value) if p == start else o) for s, p, o in ts] for f, ts in g.items()}) == "refuse:period"
    assert verdict(lambda g: {**g, "shapes.ttl": [t for t in g["shapes.ttl"] if t[1] != start]}) == "fail:period"


def test_the_first_day_of_the_calendar_is_not_an_error(pack):
    set_value(pack, "report-change", "validFrom", "0001-01-01")
    without(pack[0], "REPORT_OLD", "validFrom")
    assert ask(sealed(pack), "monthly-report", "2026-08-01")["reason"] == "period-not-stated"


def test_a_rule_under_a_new_name_says_where_it_went(pack):
    for a in entry(pack[0], "report-change"):
        if a["predicate"] == "alias":
            a["object"]["value"] = "counted member"
    got = ask(sealed(pack), "monthly-report", "2026-08-01")
    assert got["reason"] == "no-rule-in-effect" and [(r["rule"], r["valid_from"]) for r in got["replaced_by"]] == [(ID["REPORT_NEW"], "2026-07-01")]


def test_missing_parts_are_named_and_not_a_python_error(pack, tmp_path):
    without(pack[0], "REPORT_NEW", "distinctBy", "definition")
    without(pack[0], "STATUS", "field")
    snap = sealed(pack)
    got = ask(snap, "monthly-report", "2026-08-01")
    assert (got["result"], got["definition"], got["members_not_determined"]) == ("resolved", None, ["distinctBy", "statusBy column"]) and "members" not in got
    with pytest.raises(ExportRefused) as e:
        export(snap, True, tmp_path / "out", O.prof())
    assert e.value.code == "refuse:incomplete"
    assert {"record": ID["REPORT_NEW"], "missing": ["definition", "distinctBy", "statusBy column"]} in e.value.detail["incomplete"]


@pytest.mark.parametrize("bad,reason", [
    (claim("REPORT_OLD", "replaces", "@REPORT_NEW"), "replaces-loop"),
    (claim("REPORT_OLD", "replaces", "@REPORT_OLD"), "replaces-loop"),
    (claim("REPORT_OLD", "replaces", "@MEMBERSHIP"), "invalid-value"),
    (claim("MEMBERSHIP", "replaces", "@REPORT_OLD"), "invalid-value"),
    (claim("REPORT_OLD", "replaces", "the first one"), "invalid-value"),
    (claim("REPORT_OLD", "validTo", "June 2026"), "invalid-value"),
    (claim("REPORT_OLD", "validTo", "2026-06-31"), "invalid-value"),
    (claim("REPORT_OLD", "validTo", "20260630"), "invalid-value"),
])
def test_a_wrong_link_or_date_stops_the_review(pack, bad, reason):
    entry(pack[0], "report-rule").append(bad)
    with pytest.raises(InvalidClaims) as e:
        check_reviewable(candidates(pack))
    assert {r["reason"] for r in e.value.refusals} == {reason}


@pytest.mark.parametrize("head,want", [
    ("date: 2026-03-01", {"date": "2026-03-01", "date_field": "date"}),
    ("date: 2026-03-01T09:30:00Z\ndecided: 2026-02-01", {"date": "2026-03-01", "date_field": "date"}),
    ("date: next week\ndecided: '2026-02-01'", {"date": "2026-02-01", "date_field": "decided"}),
    ("timestamp: 2026-02-03T08:00:00Z", {"date": "2026-02-03", "date_field": "timestamp"}),
    ("timestamp: 2026-02-03\ncreated: 2026-01-09", {"date": "2026-01-09", "date_field": "created"}),
    ("date: 2026-01-01oops", {}), ("date: 2026-01-01Toops", {}),
    ("date: '2026-01-01t09:30'", {"date": "2026-01-01", "date_field": "date"}), ("a: " + "[" * 5000, {}),
    ("date: 2026-02-30", {}), ("title: [", {}), ("- a list", {}), ("title: x", {}),
])
def test_source_dates(head, want):
    assert source_date(f"---\n{head}\n---\n\n# Note\n") == want


def test_no_header_no_date():
    assert source_date("\ufeff---\ndate: 2026-03-01\n---\n")["date"] == "2026-03-01"
    assert source_date("# Note\ndate: 2026-03-01\n") == {}


def test_the_commands_accept_the_pack(tmp_path):
    shutil.copytree(FIX, tmp_path / "pack")
    subprocess.run([sys.executable, "pack/pack.py", "."], cwd=tmp_path, check=True)
    commit_list(tmp_path, json.loads((tmp_path / "scope.json").read_text()))
    src = ["--manifest", "manifest.json", "--fixture-root", "pack"]
    for args in (["render", *src, "--out", "review/ontology.md"], ["seal", *src, "--review", "review", "--state", "state"]):
        if args[0] == "seal":
            (tmp_path / "review/dispositions.json").write_text('{"dispositions": []}')
        r = subprocess.run([sys.executable, str(ROOT / "scripts/onkc"), *args], cwd=tmp_path, capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
    assert json.loads(r.stdout)["blocked"] == [ID["LOCKER"]]


def test_the_pack_fits_the_schema(pack):
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((O.CON / "schema.json").read_text())
    for c in candidates(pack)["claims"]:
        jsonschema.validate(c, {"$ref": "#/$defs/claim", **schema})


