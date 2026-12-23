#!/usr/bin/env python3
"""Build the REL-001 enrollment contract v1: manifests, evidence scope, review
replay, independent expected outputs, digest vectors and the lock.

This is the oracle (ticket A). It must not import anything from src/. The
implementation (tickets B and C) must reproduce these results on its own.

Run from the repository root:

    python3 contracts/rel-001/v1/oracle/build_contract.py

It rewrites generated files and the lock. Hand-authored inputs (the source
Markdown under fixtures/enrollment/v1/**/sources) are read, never written.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import jcs  # noqa: E402

ROOT = HERE.parents[3]
CONTRACT = ROOT / "contracts" / "rel-001" / "v1"
FIX = ROOT / "fixtures" / "enrollment" / "v1"

SCHEMA_VERSION = 1
FIXTURE_ID = "enrollment-v1"
# Q-011 decided by Rick on 2026-12-21: a separate ns host on spillwave.com.
# The base never resolves during the pilot (Q-005).
NAMESPACE = {
    "literal": "https://ns.spillwave.com/onkc/",
    "status": "decided",
    "decision": "Q-011 decided 2026-12-21 by Rick Hightower: separate ns host on spillwave.com",
    "dereference": False,
}
ACTOR = "data-engineer-01"
SCOPE_ID = "rel001-v1-data-engineer-01"
REQUESTED_SCOPE = "enrollment-pilot"
PROFILE_ID = "rel001-export-v1"
CENSUS_DATE = "2026-10-01"

# ---------------------------------------------------------------- identities
SYMBOLS = [
    # symbol, record type, kind (None = not a record)
    ("ONTOLOGY", None, "ontology"),
    ("STUDENT_CLASS", "OntologyConcept", "class"),
    ("STUDENT_CONCEPT", "OntologyConcept", "concept"),
    ("REGISTRATION_CLASS", "OntologyConcept", "class"),
    ("REGISTRATION_CONCEPT", "OntologyConcept", "concept"),
    ("REGISTERS_FOR", "Property", "object"),
    ("STUDENT_ID", "Property", "datatype"),
    ("STATUS", "Property", "datatype"),
    ("EFFECTIVE_DATE", "Property", "datatype"),
    ("CENSUS", "BusinessRule", "rule"),
    ("ADVISING", "BusinessRule", "rule"),
    ("EX_S001", "OntologyConcept", "individual"),
    ("EX_R001", "OntologyConcept", "individual"),
]
_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
_TS0 = 1797811200000  # 2026-12-21T00:00:00Z


def _ulid(index: int, symbol: str) -> str:
    rand = hashlib.sha256(f"onkc-rel001-v1:{symbol}".encode()).digest()[:10]
    value = ((_TS0 + index) << 80) | int.from_bytes(rand, "big")
    out = []
    for _ in range(26):
        out.append(_CROCKFORD[value & 31])
        value >>= 5
    return "".join(reversed(out))


ID = {sym: _ulid(i, sym) for i, (sym, _, _) in enumerate(SYMBOLS)}
SYM = {v: k for k, v in ID.items()}
RECORD_TYPES = {ID[s]: (t, k) for s, t, k in SYMBOLS if t}


def ref(sym: str) -> dict:
    return {"id": ID[sym]}


def val(v) -> dict:
    return {"value": v}


SINGLE_VALUED = {
    "label", "definition", "purpose", "validFrom", "validTo", "allowedStatus", "distinctBy",
    "statusBy", "appliesTo", "domain", "range", "datatype", "minCount", "maxCount", "field",
    "conceptOf", "instanceOf",
}

# ------------------------------------------------------------ assertions
DEF_REG = "One row per registration of a student, with its status and the day that status takes effect."
DEF_STU = "A person identified by a stable student ID."
DEF_CENSUS = ("For the annual census, a student is enrolled when they hold at least one registration with "
              "status registered on the census date. Each student counts once, by student ID.")
DEF_ADVISING = ("For advising outreach, a student is enrolled when they hold a registration with status "
                "registered or on-leave as of the supplied date. Each student counts once, by student ID.")


def rule_assertions(sym, label, definition, purpose, start, end, statuses):
    return [
        (sym, "label", val(label), "observed"),
        (sym, "alias", val("enrolled"), "observed"),
        (sym, "definition", val(definition), "observed"),
        (sym, "purpose", val(purpose), "observed"),
        (sym, "validFrom", val(start), "observed"),
        (sym, "validTo", val(end), "observed"),
        (sym, "allowedStatus", val(sorted(statuses)), "observed"),
        (sym, "distinctBy", ref("STUDENT_ID"), "observed"),
        (sym, "statusBy", ref("STATUS"), "observed"),
        (sym, "appliesTo", ref("REGISTRATION_CLASS"), "observed"),
    ]


def prop(sym, label, datatype, field):
    return [
        (sym, "label", val(label), "observed"),
        (sym, "domain", ref("REGISTRATION_CLASS"), "observed"),
        (sym, "datatype", val(datatype), "observed"),
        (sym, "minCount", val(1), "observed"),
        (sym, "maxCount", val(1), "observed"),
        (sym, "field", val(field), "observed"),
    ]


ENTRIES = {
    # key: (family, relative_path, source_id, anchor, kind, assertions)
    "registration-grain": ("dekc", "dekc/tables/registration.md", "dekc:table/enrollment.registration",
                           "registration-grain", "assertions", [
        ("REGISTRATION_CLASS", "label", val("Registration"), "observed"),
        ("REGISTRATION_CLASS", "definition", val(DEF_REG), "observed"),
        ("REGISTRATION_CONCEPT", "label", val("Registration"), "observed"),
        ("REGISTRATION_CONCEPT", "definition", val(DEF_REG), "observed"),
        ("REGISTRATION_CONCEPT", "conceptOf", ref("REGISTRATION_CLASS"), "observed"),
        ("STUDENT_CLASS", "label", val("Student"), "inferred"),
        ("STUDENT_CLASS", "definition", val(DEF_STU), "inferred"),
        ("STUDENT_CONCEPT", "label", val("Student"), "inferred"),
        ("STUDENT_CONCEPT", "definition", val(DEF_STU), "inferred"),
        ("STUDENT_CONCEPT", "conceptOf", ref("STUDENT_CLASS"), "inferred"),
        ("REGISTERS_FOR", "label", val("registers for"), "inferred"),
        ("REGISTERS_FOR", "domain", ref("STUDENT_CLASS"), "inferred"),
        ("REGISTERS_FOR", "range", ref("REGISTRATION_CLASS"), "inferred"),
        *prop("STUDENT_ID", "student id", "xsd:string", "registration.student_id"),
        *prop("STATUS", "status", "xsd:string", "registration.status"),
        *prop("EFFECTIVE_DATE", "effective date", "xsd:date", "registration.effective_date"),
    ]),
    "registration-status-lifecycle": ("dekc", "dekc/tables/registration.md", "dekc:table/enrollment.registration",
                                      "registration-status-lifecycle", "assertions", [
        ("REGISTRATION_CLASS", "transition",
         val({"event": "leave starts", "from": "registered", "to": "on-leave"}), "observed"),
    ]),
    "registration-rows": ("dekc", "dekc/tables/registration.md", "dekc:table/enrollment.registration",
                          "registration-rows", "rows", [
        ("EX_S001", "label", val("Student S001"), "observed"),
        ("EX_S001", "instanceOf", ref("STUDENT_CLASS"), "observed"),
        ("EX_R001", "label", val("Registration R001"), "observed"),
        ("EX_R001", "instanceOf", ref("REGISTRATION_CLASS"), "observed"),
        ("EX_S001", "relatesTo", {"id": ID["EX_R001"], "via": ID["REGISTERS_FOR"]}, "observed"),
    ]),
    "roster-path": ("dekc", "dekc/lineage/roster.md", "dekc:lineage/registration-to-enrollment-roster",
                    "roster-path", "assertions", [
        ("ADVISING", "alias", val("enrolled"), "observed"),
        ("ADVISING", "allowedStatus", val(["registered"]), "observed"),
    ]),
    "census-rule": ("pkc", "pkc/decisions/census.md", "pkc:decision/adr-annual-census-enrollment",
                    "census-rule", "assertions",
                    rule_assertions("CENSUS", "Annual census enrollment", DEF_CENSUS, "annual-census",
                                    CENSUS_DATE, CENSUS_DATE, ["registered"])),
    "outreach-rule": ("pkc", "pkc/decisions/advising.md", "pkc:decision/adr-advising-outreach-enrollment",
                      "outreach-rule", "assertions",
                      rule_assertions("ADVISING", "Advising outreach enrollment", DEF_ADVISING,
                                      "advising-outreach", "2026-09-01", "2026-12-31",
                                      ["registered", "on-leave"])),
    "restricted-policy": ("pkc", "pkc/decisions/restricted.md", "pkc:decision/adr-restricted-enrollment-exception",
                          "restricted-policy", "assertions", [
        ("CENSUS", "validTo", val("2027-12-31"), "observed"),
    ]),
}
ENTRY_ORDER = list(ENTRIES)
DENIED_KEYS = {"restricted-policy"}
DENIED_MARKER = "DENIED-V1-7Q"

# Revisions: which source root serves each relative path.
REVISIONS = {
    "a": {"root": "sources", "overrides": {}},
    "b": {"root": "sources", "overrides": {"pkc/decisions/census.md": "revisions/b/sources"}},
    "holdout": {"root": "sources", "overrides": {"pkc/decisions/advising.md": "holdout/sources"},
                "assertion_overrides": {"outreach-rule": rule_assertions(
                    "ADVISING", "Advising outreach enrollment", DEF_ADVISING, "advising-outreach",
                    "2026-09-01", "2026-12-15", ["registered", "on-leave"])}},
}


# ------------------------------------------------------------------ helpers
def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def write_json(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=False) + "\n", encoding="utf-8")


ANCHOR_RE = re.compile(r"^#{1,6} .*\{#([a-z0-9-]+)\}\s*$")


def anchors(text: str) -> list[str]:
    return [m.group(1) for line in text.splitlines() if (m := ANCHOR_RE.match(line))]


def section(text: str, anchor: str) -> str:
    lines = text.splitlines()
    out, inside, level = [], False, 0
    for line in lines:
        m = ANCHOR_RE.match(line)
        if m:
            this_level = len(line) - len(line.lstrip("#"))
            if inside and this_level <= level:
                break
            if m.group(1) == anchor:
                inside, level = True, this_level
                continue
        if inside:
            out.append(line)
    return "\n".join(out)


def claim_id(subject, predicate, obj, pin) -> str:
    return "clm_" + jcs.digest([subject, predicate, obj, pin])[:24]


def conflict_group(subject, predicate) -> str:
    return "cg_" + jcs.digest([subject, predicate])[:16]


# ----------------------------------------------------------- manifest + scope
def entry_root(rev: dict, relative_path: str) -> str:
    return rev["overrides"].get(relative_path, rev["root"])


def build_manifest(rev_key: str) -> dict:
    rev = REVISIONS[rev_key]
    entries = []
    for key in ENTRY_ORDER:
        family, rpath, source_id, anchor, kind, assertions = ENTRIES[key]
        assertions = rev.get("assertion_overrides", {}).get(key, assertions)
        root = entry_root(rev, rpath)
        path = FIX / root / rpath
        digest = sha256_file(path)
        e = {
            "entry_id": key,
            "family": family,
            "source_id": source_id,
            "root": root,
            "relative_path": rpath,
            "revision": digest,
            "sha256": digest,
            "anchor": anchor,
            "kind": kind,
            "requested_scope": REQUESTED_SCOPE,
            "assertions": [
                {"subject": ID[s], "predicate": p, "object": o, "basis": b} for s, p, o, b in assertions
            ],
        }
        if key in DENIED_KEYS:
            # A submitted manifest may claim permission. Only evidence-scope.json grants it.
            e["declared_permission"] = "allow"
        entries.append(e)
    return {
        "schema_version": SCHEMA_VERSION,
        "fixture_id": FIXTURE_ID,
        "revision_label": rev_key,
        "ontology_id": ID["ONTOLOGY"],
        "subjects": [{"id": ID[s], "type": t, "kind": k} for s, t, k in SYMBOLS if t],
        "entries": entries,
    }


def build_scope(manifests: dict) -> dict:
    grants = {}
    for m in manifests.values():
        for e in m["entries"]:
            if e["entry_id"] in DENIED_KEYS:
                continue
            g = {k: e[k] for k in ("family", "source_id", "root", "relative_path", "revision", "anchor")}
            grants[jcs.canonicalize(g)] = g
    return {
        "schema_version": SCHEMA_VERSION,
        "scope_id": SCOPE_ID,
        "actor": ACTOR,
        "fixture_root": "fixtures/enrollment/v1",
        "note": "Trusted test configuration. Kept outside the submitted pack. Only an exact match on family, "
                "source_id, root, relative_path, revision and anchor grants a read.",
        "grants": sorted(grants.values(), key=lambda g: jcs.canonicalize(g)),
    }


# ------------------------------------------------------------ candidates
def pin_of(e: dict) -> dict:
    return {k: e[k] for k in ("family", "source_id", "relative_path", "revision", "anchor")}


def build_candidates(manifest: dict, scope: dict) -> dict:
    granted = {jcs.canonicalize(g) for g in scope["grants"]}
    claims, refusals, pins = {}, [], []
    for e in manifest["entries"]:
        g = {k: e[k] for k in ("family", "source_id", "root", "relative_path", "revision", "anchor")}
        if jcs.canonicalize(g) not in granted:
            refusals.append({"entry_id": e["entry_id"], "reason": "not-granted",
                             "ref": "ref_" + jcs.digest(g)[:16]})
            continue
        pin = pin_of(e)
        pins.append(pin)
        for a in e["assertions"]:
            cid = claim_id(a["subject"], a["predicate"], a["object"], pin)
            claims[cid] = {
                "id": cid, "subject": a["subject"], "predicate": a["predicate"], "object": a["object"],
                "basis": a["basis"], "status": "candidate", "scope": e["requested_scope"], "pin": pin,
                "drafted_by": "extractor", "conflict_group": None,
            }
    # conflicts: single-valued predicate with more than one distinct object on one subject
    by_sp: dict = {}
    for c in claims.values():
        by_sp.setdefault((c["subject"], c["predicate"]), []).append(c)
    groups = []
    for (s, p), cs in sorted(by_sp.items()):
        if p in SINGLE_VALUED and len({jcs.canonicalize(c["object"]) for c in cs}) > 1:
            gid = conflict_group(s, p)
            for c in cs:
                c["conflict_group"] = gid
            groups.append({"id": gid, "subject": s, "predicate": p, "claims": sorted(c["id"] for c in cs)})
    return {
        "claims": sorted(claims.values(), key=lambda c: c["id"]),
        "conflicts": groups,
        "refusals": refusals,
        "pins": sorted(pins, key=jcs.canonicalize),
    }


def build_records(manifest: dict, cand: dict, dispositions: list) -> list:
    recs = {}
    for s in manifest["subjects"]:
        recs[s["id"]] = {"id": s["id"], "type": s["type"], "kind": s["kind"], "claims": [], "dispositions": []}
    for c in cand["claims"]:
        recs[c["subject"]]["claims"].append(c)
    for d in dispositions:
        recs[d["subject"]]["dispositions"].append(d)
    out = []
    for rid in sorted(recs):
        r = recs[rid]
        r["claims"] = sorted(r["claims"], key=lambda c: c["id"])
        r["dispositions"] = sorted(r["dispositions"], key=lambda d: d["conflict_group"])
        out.append(r)
    return out


def dispositions_for(cand: dict) -> list:
    """The steward's recorded resolution of the advising status conflict (written in the PR)."""
    out = []
    for g in cand["conflicts"]:
        assert SYM[g["subject"]] == "ADVISING" and g["predicate"] == "allowedStatus", g
        credited = [c["id"] for c in cand["claims"] if c["id"] in g["claims"] and c["pin"]["family"] == "pkc"]
        excluded = [c["id"] for c in cand["claims"] if c["id"] in g["claims"] and c["pin"]["family"] == "dekc"]
        out.append({
            "subject": g["subject"], "conflict_group": g["id"], "predicate": g["predicate"],
            "credited": sorted(credited), "excluded": sorted(excluded),
            "rationale": "The PKC decision is recorded advising policy. The DEKC extract is legacy query "
                         "behavior and is not policy (R-001).",
        })
    return out


# ------------------------------------------------------------ review document
def _value(records_by_id, sym, pred):
    r = records_by_id[ID[sym]]
    vals = {jcs.canonicalize(c["object"]): c["object"] for c in r["claims"] if c["predicate"] == pred}
    excluded = {x for d in r["dispositions"] for x in d["excluded"]}
    vals = {k: v for k, v in vals.items()
            if not all(c["id"] in excluded for c in r["claims"]
                       if c["predicate"] == pred and jcs.canonicalize(c["object"]) == k)}
    assert len(vals) == 1, (sym, pred, vals)
    return next(iter(vals.values()))


def node(sym):
    return "n_" + ID[sym]


def render_review(records: list, rev_key: str) -> tuple[str, dict]:
    by_id = {r["id"]: r for r in records}
    label = lambda s: _value(by_id, s, "label")["value"]  # noqa: E731
    concept = [
        "classDiagram",
        f'    class {node("STUDENT_CLASS")}["{label("STUDENT_CLASS")}"]',
        f'    class {node("REGISTRATION_CLASS")}["{label("REGISTRATION_CLASS")}"]',
        f'    class {node("CENSUS")}["{label("CENSUS")}"]',
        f'    class {node("ADVISING")}["{label("ADVISING")}"]',
        f'    {node("STUDENT_CLASS")} --> {node("REGISTRATION_CLASS")} : {label("REGISTERS_FOR")}',
        f'    {node("CENSUS")} ..> {node("REGISTRATION_CLASS")} : applies to',
        f'    {node("ADVISING")} ..> {node("REGISTRATION_CLASS")} : applies to',
    ]
    obj = [
        "flowchart LR",
        f'    {node("EX_S001")}["{label("EX_S001")}"] -->|"{label("REGISTERS_FOR")}"| {node("EX_R001")}["{label("EX_R001")}"]',
    ]
    life = ["stateDiagram-v2", "    [*] --> registered", "    registered --> on_leave : leave starts"]
    fields = []
    for sym in ("STUDENT_ID", "STATUS", "EFFECTIVE_DATE"):
        dt = _value(by_id, sym, "datatype")["value"].split(":")[1]
        col = _value(by_id, sym, "field")["value"].split(".")[1]
        fields.append(f"        {dt} {col}")
    er = ["erDiagram", "    REGISTRATION {", *fields, "    }"]
    expected_views = {
        "concept": {"nodes": sorted(ID[s] for s in ("STUDENT_CLASS", "REGISTRATION_CLASS", "CENSUS", "ADVISING")),
                    "edges": sorted([[ID["STUDENT_CLASS"], ID["REGISTERS_FOR"], ID["REGISTRATION_CLASS"]],
                                     [ID["CENSUS"], "appliesTo", ID["REGISTRATION_CLASS"]],
                                     [ID["ADVISING"], "appliesTo", ID["REGISTRATION_CLASS"]]])},
        "object": {"nodes": sorted([ID["EX_S001"], ID["EX_R001"]]),
                   "edges": [[ID["EX_S001"], ID["REGISTERS_FOR"], ID["EX_R001"]]]},
        "lifecycle": [{"subject": ID["REGISTRATION_CLASS"], "states": ["on-leave", "registered"],
                       "transitions": [["registered", "on-leave", "leave starts"]]}],
        "schema": [{"table": "registration",
                    "fields": sorted([ID["STUDENT_ID"], ID["STATUS"], ID["EFFECTIVE_DATE"]]),
                    "columns": ["effective_date", "status", "student_id"]}],
    }
    rules = []
    for sym in ("CENSUS", "ADVISING"):
        rules.append(f"| `{ID[sym]}` | {label(sym)} | {_value(by_id, sym, 'purpose')['value']} | "
                     f"{_value(by_id, sym, 'validFrom')['value']} | {_value(by_id, sym, 'validTo')['value']} | "
                     f"{', '.join(_value(by_id, sym, 'allowedStatus')['value'])} | student id |")
    # Source numbers: the pins of the claims, in canonical order. [S1] cites one.
    order = sorted({jcs.canonicalize(c["pin"]) for r in records for c in r["claims"]})
    pin_at = {jcs.canonicalize(c["pin"]): c["pin"] for r in records for c in r["claims"]}

    def cited(sym, pred, text):
        """The text, then every source that gives this value and was not excluded."""
        r = by_id[ID[sym]]
        dropped = {x for d in r["dispositions"] for x in d["excluded"]}
        refs = sorted({(order.index(jcs.canonicalize(c["pin"])) + 1, c["basis"]) for c in r["claims"]
                       if c["predicate"] == pred and c["id"] not in dropped})
        marks = [f"S{n} inferred" if basis == "inferred" else f"S{n}" for n, basis in refs]
        return f"{text} [{', '.join(marks)}]"

    def plain(sym, pred):
        return cited(sym, pred, _value(by_id, sym, pred)["value"])

    def ref(sym, pred):
        return cited(sym, pred, label(SYM[_value(by_id, sym, pred)["id"]]))

    terms = []
    for cls, con in (("STUDENT_CLASS", "STUDENT_CONCEPT"), ("REGISTRATION_CLASS", "REGISTRATION_CONCEPT")):
        terms += [f"### {label(cls)}", "", f"- ID: `{ID[cls]}`", f"- Name: {plain(cls, 'label')}",
                  f"- Definition: {plain(cls, 'definition')}"]
        if cls == "REGISTRATION_CLASS":
            terms.append("- Status change: " + cited(cls, "transition", "registered to on-leave, when leave starts"))
        terms += ["- " + cited(con, "conceptOf", f"Concept record, which adds nothing to this: `{ID[con]}`"), ""]
    details = []
    for sym in ("CENSUS", "ADVISING"):
        details += ["", f"### {label(sym)}", "", f"- ID: `{ID[sym]}`", f"- Name: {plain(sym, 'label')}",
                    f"- Definition: {plain(sym, 'definition')}", f"- Other name: {plain(sym, 'alias')}",
                    f"- Purpose: {plain(sym, 'purpose')}", f"- Valid from: {plain(sym, 'validFrom')}",
                    f"- Valid to: {plain(sym, 'validTo')}", f"- Applies to: {ref(sym, 'appliesTo')}",
                    f"- Status column: {ref(sym, 'statusBy')}",
                    "- Allowed status: " + cited(sym, "allowedStatus",
                                                 ", ".join(_value(by_id, sym, "allowedStatus")["value"])),
                    f"- Counted once by: {ref(sym, 'distinctBy')}"]
    columns = []
    for sym in ("STUDENT_ID", "STATUS", "EFFECTIVE_DATE"):
        cells = [f"`{ID[sym]}`", plain(sym, "label"), ref(sym, "domain"), plain(sym, "field"),
                 plain(sym, "datatype"), plain(sym, "minCount"), plain(sym, "maxCount"), ""]
        columns.append("| " + " | ".join(cells) + " |")
    link = f"{label('REGISTERS_FOR')} {label('EX_R001')}"
    examples = []
    for sym in ("EX_S001", "EX_R001"):
        examples += [f"### {label(sym)}", "", f"- ID: `{ID[sym]}`", f"- Name: {plain(sym, 'label')}",
                     f"- Example of: {ref(sym, 'instanceOf')}"]
        examples += ["- Related to: " + cited(sym, "relatesTo", link)] if sym == "EX_S001" else []
        examples.append("")
    disp = []
    for r in records:
        for d in r["dispositions"]:
            assert d["predicate"] == "allowedStatus"
            disp.append(f"- `{d['conflict_group']}` on {label(SYM[r['id']])} (`{r['id']}`), Allowed status "
                        f"(allowedStatus): {d['rationale']}")
            for c in r["claims"]:
                if c["id"] in d["credited"] + d["excluded"]:
                    word = "Credited" if c["id"] in d["credited"] else "Excluded"
                    n = order.index(jcs.canonicalize(c["pin"])) + 1
                    disp.append(f"  - {word} `{c['id']}`: {', '.join(c['object']['value'])} [S{n}]")
    sources = []
    for n, k in enumerate(order, 1):
        p = pin_at[k]
        sources.append(f"- S{n}: `{p['source_id']}` ({p['family'].upper()}), file `{p['relative_path']}`, "
                       f"section `{p['anchor']}`, revision `{p['revision'][:12]}`")
    doc = "\n".join([
        "# Enrollment ontology review",
        "",
        "Synthetic ONKC REL-001 fixture. Every identity, date and record here is invented test data.",
        "",
        "Each value ends with its source, such as [S1]. The list of sources is at the end. \"inferred\" means that "
        "the source does not say it in so many words.",
        "",
        "## Terms", "", *terms,
        "## Scoped rules",
        "",
        "| ID | Rule | Purpose | Valid from | Valid to | Allowed status | Distinct by |",
        "|---|---|---|---|---|---|---|",
        *rules, *details,
        "",
        "## Conflicts and dispositions",
        "",
        *(disp or ["None."]),
        "",
        "## Relations", "", f"### {label('REGISTERS_FOR')}", "", f"- ID: `{ID['REGISTERS_FOR']}`",
        f"- Name: {plain('REGISTERS_FOR', 'label')}", f"- From: {ref('REGISTERS_FOR', 'domain')}",
        f"- To: {ref('REGISTERS_FOR', 'range')}",
        "",
        "## Columns", "",
        "| ID | Name | Belongs to | Column | Type | At least | At most | More |",
        "|---|---|---|---|---|---|---|---|", *columns,
        "",
        "## Examples", "", *examples,
        "## Concept view", "", "```mermaid", *concept, "```", "",
        "## Object view", "", "```mermaid", *obj, "```", "",
        "## Lifecycle view", "", f"### {label('REGISTRATION_CLASS')}", "", "```mermaid", *life, "```", "",
        "## Schema view", "", "```mermaid", *er, "```", "",
        "## Sources", "", *sources, "",
    ])
    return doc, expected_views


def snapshot_manifest(manifest, cand, records, doc_bytes: bytes) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "ontology_id": manifest["ontology_id"],
        "records": records,
        "pins": cand["pins"],
        "scope": {"scope_id": SCOPE_ID, "actor": ACTOR, "requested_scope": REQUESTED_SCOPE},
        "documents": [{"path": "review/ontology.md", "sha256": hashlib.sha256(doc_bytes).hexdigest()}],
    }


# ------------------------------------------------------------------ review
REPO = "SpillwaveSolutions/onkc-enrollment-fixture"


def head(tag: str) -> str:
    return hashlib.sha1(f"onkc-rel001-v1-head:{tag}".encode()).hexdigest()


def build_review(digests: dict) -> tuple[dict, dict, list]:
    roster = {
        "schema_version": SCHEMA_VERSION,
        "domain": "enrollment",
        "note": "Test-only trusted roster for the offline replay. It cannot authorize a real artifact.",
        "stewards": ["steward-01"],
        "principals": {
            "steward-01": {"kind": "human"},
            "author-01": {"kind": "human"},
            "guest-01": {"kind": "human"},
            "bot-01": {"kind": "bot"},
        },
    }
    prs = {
        "101": {"author": "author-01", "heads": [head("A")], "digest_by_head": {head("A"): digests["a"]}},
        "102": {"author": "author-01", "heads": [head("B")], "digest_by_head": {head("B"): digests["b"]}},
        "103": {"author": "author-01", "heads": [head("B-reject")], "digest_by_head": {head("B-reject"): digests["b"]}},
        "104": {"author": "author-01", "heads": [head("B-stale-1"), head("B-stale-2")],
                "digest_by_head": {head("B-stale-1"): digests["b"], head("B-stale-2"): digests["b"]}},
        "105": {"author": "author-01", "heads": [head("B-dismissed")],
                "digest_by_head": {head("B-dismissed"): digests["b"]}},
        "201": {"author": "author-01", "heads": [head("H")], "digest_by_head": {head("H"): digests["holdout"]}},
    }
    ev = []

    def e(eid, pr, h, who, decision, state="active", claimed_digest=None, expect="", revision=""):
        ev.append({
            "event_id": eid, "repository": REPO, "pr": int(pr), "reviewed_head": h,
            "snapshot_digest": claimed_digest or prs[pr]["digest_by_head"][h],
            "principal": who, "review_id": 900000 + len(ev) + 1, "decision": decision, "state": state,
            "_expect": expect, "_revision": revision,
        })

    e("ev-guest-approves-a", "101", head("A"), "guest-01", "APPROVED", expect="refused:not-steward", revision="a")
    e("ev-bot-approves-a", "101", head("A"), "bot-01", "APPROVED", expect="refused:bot", revision="a")
    e("ev-author-approves-a", "101", head("A"), "author-01", "APPROVED", expect="refused:self-review", revision="a")
    e("ev-steward-approves-a", "101", head("A"), "steward-01", "APPROVED", expect="approved", revision="a")
    e("ev-steward-returns-b", "102", head("B"), "steward-01", "CHANGES_REQUESTED", expect="returned", revision="b")
    e("ev-steward-rejects-b", "103", head("B-reject"), "steward-01", "REJECTED", expect="rejected", revision="b")
    e("ev-steward-stale-b", "104", head("B-stale-1"), "steward-01", "APPROVED", expect="refused:stale-head",
      revision="b")
    e("ev-steward-dismissed-b", "105", head("B-dismissed"), "steward-01", "APPROVED", state="dismissed",
      expect="refused:dismissed", revision="b")
    e("ev-steward-wrong-digest", "101", head("A"), "steward-01", "APPROVED", claimed_digest=digests["b"],
      expect="refused:digest-mismatch", revision="b")
    e("ev-unknown-approves-b", "102", head("B"), "stranger-09", "APPROVED", expect="refused:unknown-principal",
      revision="b")
    e("ev-steward-approves-holdout", "201", head("H"), "steward-01", "APPROVED", expect="approved",
      revision="holdout")

    replay = {
        "schema_version": SCHEMA_VERSION,
        "adapter": "rel001-test-replay",
        "note": "Test-only synthetic pull request history. A replay verifies behavior only and cannot "
                "authorize a real artifact.",
        "repository": REPO,
        "pull_requests": [{"number": int(n), "author": p["author"], "heads": p["heads"],
                           "current_head": p["heads"][-1], "digest_by_head": p["digest_by_head"]}
                          for n, p in prs.items()],
        "events": [{k: v for k, v in x.items() if not k.startswith("_")} for x in ev],
    }
    expected = [{"event_id": x["event_id"], "revision": x["_revision"], "outcome": x["_expect"]} for x in ev]
    return roster, replay, expected


# ------------------------------------------------------------------ roster
def roster_ids(kind: str) -> list[str]:
    if kind == "expected":
        return [f"S{n:05d}" for n in range(1, 32001)]
    if kind == "observed":
        return [f"S{n:05d}" for n in range(1, 32000)] + ["S32001"]
    if kind == "control":
        return list(reversed(roster_ids("expected")))
    raise ValueError(kind)


def roster_bytes(kind: str) -> bytes:
    return ("\n".join(roster_ids(kind)) + "\n").encode()


# ------------------------------------------------------------------ graphs
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
XSD = "http://www.w3.org/2001/XMLSchema#"
OWL = "http://www.w3.org/2002/07/owl#"
SKOS = "http://www.w3.org/2004/02/skos/core#"
SH = "http://www.w3.org/ns/shacl#"
DCT = "http://purl.org/dc/terms/"


def iri(x: str) -> str:
    return f"<{x}>"


def lit(v, dt=None, lang=None) -> str:
    s = str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r")
    if lang:
        return f'"{s}"@{lang}'
    if dt and dt != XSD + "string":
        return f'"{s}"^^<{dt}>'
    return f'"{s}"'


def build_graphs(records: list, digest: str, pins_by_subject: dict) -> dict:
    """Independent expectation of the three export graphs for an approved revision."""
    N = NAMESPACE["literal"]
    P = N + "profile/" + PROFILE_ID + "/"
    by_id = {r["id"]: r for r in records}
    R = lambda s: iri(N + ID[s])  # noqa: E731
    v = lambda s, p: _value(by_id, s, p)  # noqa: E731
    ont = N + ID["ONTOLOGY"]
    version = f"{ont}/v/{digest}"
    o, d, s = [], [], []

    # ontology.ttl
    o += [f"{iri(ont)} {iri(RDF+'type')} {iri(SKOS+'ConceptScheme')}",
          f"{iri(ont)} {iri(SKOS+'prefLabel')} {lit('Enrollment ontology', lang='en')}",
          f"{iri(ont)} {iri(P+'approvedDigest')} {lit(digest)}",
          f"{iri(ont)} {iri(P+'approvalStatus')} {lit('approved')}",
          f"{iri(ont)} {iri(P+'profile')} {lit(PROFILE_ID)}"]

    def sources(sym, out):
        for pin in pins_by_subject[ID[sym]]:
            out.append(f"{R(sym)} {iri(DCT+'source')} "
                       f"{lit(pin['family'] + ':' + pin['source_id'] + '@' + pin['revision'] + '#' + pin['anchor'])}")

    for sym in ("STUDENT_CONCEPT", "REGISTRATION_CONCEPT"):
        cls = v(sym, "conceptOf")["id"]
        o += [f"{R(sym)} {iri(RDF+'type')} {iri(SKOS+'Concept')}",
              f"{R(sym)} {iri(SKOS+'inScheme')} {iri(ont)}",
              f"{R(sym)} {iri(SKOS+'prefLabel')} {lit(v(sym, 'label')['value'], lang='en')}",
              f"{R(sym)} {iri(SKOS+'definition')} {lit(v(sym, 'definition')['value'], lang='en')}",
              f"{R(sym)} {iri(P+'conceptOf')} {iri(N + cls)}",
              f"{R(sym)} {iri(P+'approvalStatus')} {lit('approved')}"]
        sources(sym, o)
    o.append(f"{R('STUDENT_CONCEPT')} {R('REGISTERS_FOR')} {R('REGISTRATION_CONCEPT')}")
    for sym in ("STUDENT_CLASS", "REGISTRATION_CLASS"):
        # class provenance is material; the OWL file carries no annotations beyond the allowlist
        sources(sym, o)
    for sym in ("STUDENT_ID", "STATUS", "EFFECTIVE_DATE", "REGISTERS_FOR"):
        o += [f"{R(sym)} {iri(RDF+'type')} {iri(RDF+'Property')}",
              f"{R(sym)} {iri(RDFS+'label')} {lit(v(sym, 'label')['value'], lang='en')}",
              f"{R(sym)} {iri(P+'approvalStatus')} {lit('approved')}"]
        if sym != "REGISTERS_FOR":
            o.append(f"{R(sym)} {iri(P+'field')} {lit(v(sym, 'field')['value'])}")
        sources(sym, o)
    for sym in ("CENSUS", "ADVISING"):
        o += [f"{R(sym)} {iri(RDF+'type')} {iri(P+'ScopedRule')}",
              f"{R(sym)} {iri(SKOS+'inScheme')} {iri(ont)}",
              f"{R(sym)} {iri(SKOS+'prefLabel')} {lit(v(sym, 'label')['value'], lang='en')}",
              f"{R(sym)} {iri(SKOS+'altLabel')} {lit('enrolled', lang='en')}",
              f"{R(sym)} {iri(SKOS+'definition')} {lit(v(sym, 'definition')['value'], lang='en')}",
              f"{R(sym)} {iri(P+'purpose')} {lit(v(sym, 'purpose')['value'])}",
              f"{R(sym)} {iri(P+'validFrom')} {lit(v(sym, 'validFrom')['value'], XSD+'date')}",
              f"{R(sym)} {iri(P+'validTo')} {lit(v(sym, 'validTo')['value'], XSD+'date')}",
              f"{R(sym)} {iri(P+'distinctBy')} {iri(N + v(sym, 'distinctBy')['id'])}",
              f"{R(sym)} {iri(P+'statusBy')} {iri(N + v(sym, 'statusBy')['id'])}",
              f"{R(sym)} {iri(P+'appliesTo')} {iri(N + v(sym, 'appliesTo')['id'])}",
              f"{R(sym)} {iri(P+'approvalStatus')} {lit('approved')}"]
        for st in v(sym, "allowedStatus")["value"]:
            o.append(f"{R(sym)} {iri(P+'allowedStatus')} {lit(st)}")
        sources(sym, o)

    # declarations.ttl
    d += [f"{iri(ont)} {iri(RDF+'type')} {iri(OWL+'Ontology')}",
          f"{iri(ont)} {iri(OWL+'versionIRI')} {iri(version)}",
          f"{iri(ont)} {iri(RDFS+'label')} {lit('Enrollment ontology', lang='en')}"]
    for sym in ("STUDENT_CLASS", "REGISTRATION_CLASS"):
        d += [f"{R(sym)} {iri(RDF+'type')} {iri(OWL+'Class')}",
              f"{R(sym)} {iri(RDFS+'label')} {lit(v(sym, 'label')['value'], lang='en')}",
              f"{R(sym)} {iri(RDFS+'comment')} {lit(v(sym, 'definition')['value'], lang='en')}",
              f"{R(sym)} {iri(RDFS+'isDefinedBy')} {iri(ont)}"]
    for sym, kind in (("REGISTERS_FOR", "ObjectProperty"), ("STUDENT_ID", "DatatypeProperty"),
                      ("STATUS", "DatatypeProperty"), ("EFFECTIVE_DATE", "DatatypeProperty")):
        d += [f"{R(sym)} {iri(RDF+'type')} {iri(OWL+kind)}",
              f"{R(sym)} {iri(RDFS+'label')} {lit(v(sym, 'label')['value'], lang='en')}",
              f"{R(sym)} {iri(RDFS+'isDefinedBy')} {iri(ont)}"]

    # shapes.ttl
    reg = N + ID["REGISTRATION_CLASS"]
    stu = N + ID["STUDENT_CLASS"]
    s += [f"{iri(reg + '/shape')} {iri(RDF+'type')} {iri(SH+'NodeShape')}",
          f"{iri(reg + '/shape')} {iri(SH+'targetClass')} {iri(reg)}"]
    for sym in ("STUDENT_ID", "STATUS", "EFFECTIVE_DATE"):
        ps = iri(f"{reg}/shape/{ID[sym]}")
        dt = v(sym, "datatype")["value"].replace("xsd:", XSD)
        s += [f"{iri(reg + '/shape')} {iri(SH+'property')} {ps}",
              f"{ps} {iri(RDF+'type')} {iri(SH+'PropertyShape')}",
              f"{ps} {iri(SH+'path')} {R(sym)}",
              f"{ps} {iri(SH+'datatype')} {iri(dt)}",
              f"{ps} {iri(SH+'minCount')} {lit(1, XSD+'integer')}",
              f"{ps} {iri(SH+'maxCount')} {lit(1, XSD+'integer')}"]
    ps = iri(f"{stu}/shape/{ID['REGISTERS_FOR']}")
    s += [f"{iri(stu + '/shape')} {iri(RDF+'type')} {iri(SH+'NodeShape')}",
          f"{iri(stu + '/shape')} {iri(SH+'targetClass')} {iri(stu)}",
          f"{iri(stu + '/shape')} {iri(SH+'property')} {ps}",
          f"{ps} {iri(RDF+'type')} {iri(SH+'PropertyShape')}",
          f"{ps} {iri(SH+'path')} {R('REGISTERS_FOR')}",
          f"{ps} {iri(SH+'class')} {iri(reg)}"]
    for sym in ("CENSUS", "ADVISING"):
        rs = N + ID[sym] + "/shape"
        ps = iri(f"{rs}/{ID['STATUS']}")
        pattern = "^(" + "|".join(v(sym, "allowedStatus")["value"]) + ")$"
        s += [f"{iri(rs)} {iri(RDF+'type')} {iri(SH+'NodeShape')}",
              f"{iri(rs)} {iri(RDFS+'label')} {lit(v(sym, 'label')['value'], lang='en')}",
              f"{iri(rs)} {iri(P+'scopedRule')} {R(sym)}",
              f"{iri(rs)} {iri(P+'purpose')} {lit(v(sym, 'purpose')['value'])}",
              f"{iri(rs)} {iri(P+'validFrom')} {lit(v(sym, 'validFrom')['value'], XSD+'date')}",
              f"{iri(rs)} {iri(P+'validTo')} {lit(v(sym, 'validTo')['value'], XSD+'date')}",
              f"{iri(rs)} {iri(P+'distinctBy')} {R('STUDENT_ID')}",
              f"{iri(rs)} {iri(SH+'property')} {ps}",
              f"{ps} {iri(RDF+'type')} {iri(SH+'PropertyShape')}",
              f"{ps} {iri(SH+'path')} {R('STATUS')}",
              f"{ps} {iri(SH+'minCount')} {lit(1, XSD+'integer')}",
              f"{ps} {iri(SH+'pattern')} {lit(pattern)}"]

    def nq(lines):
        return "".join(sorted({ln + " .\n" for ln in lines}))

    return {"ontology": nq(o), "declarations": nq(d), "shapes": nq(s), "version_iri": version}


def construct_inventory() -> list:
    """Every in-scope construct of an approved revision and whether it is material."""
    inv = []

    def add(cid, sym, what, material):
        inv.append({"construct": cid, "subject": ID[sym] if sym else None, "what": what, "material": material})

    add("ontology:identity", "ONTOLOGY", "ontology IRI and version", True)
    add("ontology:approval", "ONTOLOGY", "approved digest and approval status", True)
    for sym in ("STUDENT_CLASS", "REGISTRATION_CLASS", "STUDENT_CONCEPT", "REGISTRATION_CONCEPT",
                "REGISTERS_FOR", "STUDENT_ID", "STATUS", "EFFECTIVE_DATE", "CENSUS", "ADVISING"):
        add(f"{ID[sym]}:identity", sym, "stable IRI", True)
        add(f"{ID[sym]}:label", sym, "preferred label", False)
        add(f"{ID[sym]}:provenance", sym, "authorized source pins", True)
    for sym in ("STUDENT_CLASS", "REGISTRATION_CLASS", "STUDENT_CONCEPT", "REGISTRATION_CONCEPT"):
        add(f"{ID[sym]}:definition", sym, "definition", False)
    for sym in ("STUDENT_CONCEPT", "REGISTRATION_CONCEPT", "CENSUS", "ADVISING",
                "REGISTERS_FOR", "STUDENT_ID", "STATUS", "EFFECTIVE_DATE"):
        add(f"{ID[sym]}:approval", sym, "approval status", True)
    for sym in ("STUDENT_CONCEPT", "REGISTRATION_CONCEPT"):
        add(f"{ID[sym]}:conceptOf", sym, "link from SKOS concept to its class (distinct IDs)", False)
    for sym in ("REGISTERS_FOR",):
        add(f"{ID[sym]}:domain-range", sym, "domain Student, range Registration", False)
    for sym in ("STUDENT_ID", "STATUS", "EFFECTIVE_DATE"):
        add(f"{ID[sym]}:cardinality", sym, "exactly one per registration", False)
        add(f"{ID[sym]}:datatype", sym, "literal datatype", False)
        add(f"{ID[sym]}:field", sym, "source field mapping", False)
    for sym in ("CENSUS", "ADVISING"):
        add(f"{ID[sym]}:purpose", sym, "purpose scope", True)
        add(f"{ID[sym]}:period", sym, "inclusive validity dates", True)
        add(f"{ID[sym]}:allowedStatus", sym, "inclusion status set", True)
        add(f"{ID[sym]}:distinctBy", sym, "distinct-student grain", True)
        add(f"{ID[sym]}:alias", sym, "alias enrolled with source", False)
        add(f"{ID[sym]}:definition", sym, "rule text", False)
    add(f"{ID['REGISTRATION_CLASS']}:lifecycle", "REGISTRATION_CLASS", "status transition registered to on-leave", False)
    add(f"{ID['EX_S001']}:example", "EX_S001", "example Student S001 linked to Registration R001", False)
    return inv


# ------------------------------------------------------------------ resolve
def resolve_cases() -> list:
    c = []

    def add(case, rev, term, purpose, as_of, result, rule=None, members=None, reason=None, options=None):
        x = {"case": case, "revision": rev, "query": {"term": term, "purpose": purpose, "as_of": as_of},
             "result": result}
        if rule:
            x["rule"] = ID[rule]
        if members is not None:
            x["members"] = members
        if reason:
            x["reason"] = reason
        if options:
            x["options"] = sorted(options)
        c.append(x)

    add("E03-unreviewed", "candidate", "enrolled", "advising-outreach", "2026-10-01", "no_match",
        reason="snapshot-not-approved")
    add("E06-census", "a", "enrolled", "annual-census", "2026-10-01", "resolved", "CENSUS", ["S001"])
    add("E06-advising", "a", "enrolled", "advising-outreach", "2026-10-01", "resolved", "ADVISING",
        ["S001", "S002"])
    add("E07-missing-purpose", "a", "enrolled", None, "2026-10-01", "clarify", reason="missing-purpose",
        options=["advising-outreach", "annual-census"])
    add("E07-missing-date", "a", "enrolled", "annual-census", None, "clarify", reason="missing-as-of")
    add("E07-unsupported-purpose", "a", "enrolled", "graduation-audit", "2026-10-01", "no_match",
        reason="unsupported-purpose")
    add("E07-advising-expired", "a", "enrolled", "advising-outreach", "2027-01-01", "no_match",
        reason="no-rule-in-effect")
    add("E07-advising-start", "a", "enrolled", "advising-outreach", "2026-09-01", "resolved", "ADVISING")
    add("E07-advising-end", "a", "enrolled", "advising-outreach", "2026-12-31", "resolved", "ADVISING")
    add("E07-census-day-after", "a", "enrolled", "annual-census", "2026-10-02", "no_match",
        reason="no-rule-in-effect")
    add("E07-unknown-term", "a", "matriculated", "annual-census", "2026-10-01", "no_match",
        reason="unknown-term")
    add("E09-a-2026-12-16", "a", "enrolled", "advising-outreach", "2026-12-16", "resolved", "ADVISING")
    add("E09-holdout-2026-12-15", "holdout", "enrolled", "advising-outreach", "2026-12-15", "resolved", "ADVISING")
    add("E09-holdout-2026-12-16", "holdout", "enrolled", "advising-outreach", "2026-12-16", "no_match",
        reason="no-rule-in-effect")
    add("E05a-b-requested", "b", "enrolled", "annual-census", "2026-10-01", "no_match",
        reason="snapshot-not-approved")
    return c


# ------------------------------------------------------------------ toolchain
TOOLS = {
    "python": {"version": ">=3.11,<3.14", "role": "runtime"},
    "pip_lock": "offline/requirements-lock.txt",
    "parsers": [
        {"name": "rdflib", "version": "7.6.0", "role": "RDF parser 1"},
        {"name": "pyoxigraph", "version": "0.5.14", "role": "RDF parser 2 (Oxigraph)"},
    ],
    "canonicalizer": {"name": "rel001-nquads", "spec": "RDFC-1.0 on blank-node-free graphs",
                      "note": "Profile rel001-export-v1 forbids blank nodes, so RDFC-1.0 reduces to sorted "
                              "canonical N-Quads. A blank node in any export is a named failure."},
    "shacl_validator": {"name": "pyshacl", "version": "0.40.2"},
    "mermaid_renderer": {"name": "@mermaid-js/mermaid-cli", "version": "12.2.0",
                         "integrity": "sha512-oPfUxf4ly4MEf2wIgJh7DvtCz5mQFn9KFqCOZv5k2Vo7AtCAXO3NULy3W3UpNHDrP05Lbld7Gn6XeUgUWVpA2g=="},
    "owl_editor": {"name": "Protege", "version": "5.6.9", "status": "pinned",
                   "archive": "Protege-5.6.9-linux.tar.gz",
                   "archive_sha256": "064fa8695197e52f6e2c5010586cd5d6767391b9d2e30a8da2b9801325772ea8",
                   "note": "Recorded by the ticket D operator who witnessed the offline open (2026-12-21)."},
    "hosts": {
        "claude-code": {"build": "2.1.348", "status": "pinned"},
        "codex": {"build": "0.179.0", "status": "pinned"},
        "grok-build": {"build": "2.0.15", "status": "pinned"},
    },
}


def write_requirements_lock() -> None:
    """Pinned pip requirements. Hashes are filled from a verified local wheel cache when present."""
    p = ROOT / "offline" / "requirements-lock.txt"
    if p.exists():
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("# Filled by offline/make-cache.sh\n", encoding="utf-8")


# ------------------------------------------------------------------ main
def main() -> int:
    manifests = {k: build_manifest(k) for k in REVISIONS}
    scope = build_scope(manifests)

    # every manifest path must resolve, and the denied marker must exist only in the denied source
    for m in manifests.values():
        for e in m["entries"]:
            text = (FIX / e["root"] / e["relative_path"]).read_text(encoding="utf-8")
            assert e["anchor"] in anchors(text), (e["entry_id"], e["anchor"])
            if e["entry_id"] not in DENIED_KEYS:
                assert DENIED_MARKER not in text

    results, digests, docs, views, pins_by_rev = {}, {}, {}, {}, {}
    for k, m in manifests.items():
        cand = build_candidates(m, scope)
        disp = dispositions_for(cand)
        records = build_records(m, cand, disp)
        doc, view = render_review(records, k)
        snap = snapshot_manifest(m, cand, records, doc.encode("utf-8"))
        digests[k] = jcs.digest(snap)
        results[k] = (cand, disp, records, snap)
        docs[k], views[k] = doc, view
        pins = {}
        for c in cand["claims"]:
            pins.setdefault(c["subject"], {})[jcs.canonicalize(c["pin"])] = c["pin"]
        # pins credited for an approved export: pins of claims not excluded by a disposition
        excluded = {x for d in disp for x in d["excluded"]}
        pins_ok = {}
        for c in cand["claims"]:
            if c["id"] in excluded:
                continue
            pins_ok.setdefault(c["subject"], {})[jcs.canonicalize(c["pin"])] = c["pin"]
        pins_by_rev[k] = {s: [v[x] for x in sorted(v)] for s, v in pins_ok.items()}

    # files: manifests (submitted input), review documents and dispositions (PR content)
    write_json(FIX / "manifest.json", manifests["a"])
    write_json(FIX / "revisions" / "b" / "manifest.json", manifests["b"])
    write_json(FIX / "holdout" / "manifest.json", manifests["holdout"])
    for k, sub in (("a", FIX / "review"), ("b", FIX / "revisions" / "b" / "review"),
                   ("holdout", FIX / "holdout" / "review")):
        sub.mkdir(parents=True, exist_ok=True)
        (sub / "ontology.md").write_text(docs[k], encoding="utf-8")
        write_json(sub / "dispositions.json", {"schema_version": SCHEMA_VERSION, "revision_label": k,
                                               "dispositions": results[k][1]})

    write_json(CONTRACT / "evidence-scope.json", scope)
    roster, replay, review_expect = build_review(digests)
    write_json(CONTRACT / "steward-roster.json", roster)
    write_json(CONTRACT / "review-replay.json", replay)

    exp = FIX / "expected"
    for k in REVISIONS:
        cand, disp, records, snap = results[k]
        write_json(exp / f"ingest-{k}.json", {
            "revision": k,
            "claim_ids": [c["id"] for c in cand["claims"]],
            "claims": cand["claims"],
            "conflicts": cand["conflicts"],
            "refusals": cand["refusals"],
            "pins": cand["pins"],
        })
        write_json(exp / f"snapshot-{k}.json", {"revision": k, "digest": digests[k], "manifest": snap})
    write_json(exp / "review.json", {"events": review_expect})
    write_json(exp / "resolve.json", {
        "rows_source": {"entry_id": "registration-rows",
                        "rows": [["R001", "S001", "registered", "2026-10-01"],
                                 ["R002", "S001", "registered", "2026-10-01"],
                                 ["R003", "S002", "on-leave", "2026-10-01"],
                                 ["R004", "S003", "withdrawn", "2026-10-01"]]},
        "cases": resolve_cases(),
    })
    write_json(exp / "roster.json", {
        "recipe": {"expected": "S00001..S32000", "observed": "S00001..S31999 then S32001",
                   "control": "expected in reverse order", "format": "one ID per line, LF, trailing LF"},
        "sha256": {k: hashlib.sha256(roster_bytes(k)).hexdigest() for k in ("expected", "observed", "control")},
        "cases": [
            {"case": "E08-swap", "left": "expected", "right": "observed", "left_count": 32000,
             "right_count": 32000, "equal": False, "missing": ["S32000"], "unexpected": ["S32001"]},
            {"case": "E08-reordered", "left": "expected", "right": "control", "left_count": 32000,
             "right_count": 32000, "equal": True, "missing": [], "unexpected": []},
        ],
    })
    write_json(exp / "views.json", {"revision": "a", "views": views["a"],
                                    "variant_without_lifecycle": {"lifecycle": None}})
    graphs = build_graphs(results["a"][2], digests["a"], pins_by_rev["a"])
    gdir = exp / "graphs"
    gdir.mkdir(parents=True, exist_ok=True)
    for name in ("ontology", "declarations", "shapes"):
        (gdir / f"{name}.nq").write_text(graphs[name], encoding="utf-8")
    write_json(exp / "constructs.json", {"profile": PROFILE_ID, "constructs": construct_inventory()})
    write_json(exp / "fidelity.json", {
        "roster": "registration-rows",
        "census": {"rule": ID["CENSUS"], "members": ["S001"]},
        "advising": {"rule": ID["ADVISING"], "members": ["S001", "S002"]},
        "mutations": [
            {"id": "drop-on-leave-status", "change": "remove allowedStatus on-leave from ADVISING in every file",
             "expect": "fail:status-set"},
            {"id": "drop-distinct-grain", "change": "remove distinctBy from CENSUS in every file",
             "expect": "fail:grain"},
            {"id": "count-registrations", "change": "evaluate CENSUS by registration_id instead of student_id",
             "expect": "fail:grain"},
            {"id": "drop-approval", "change": "remove approvalStatus and approvedDigest everywhere",
             "expect": "refuse:approval"},
            {"id": "drop-purpose", "change": "remove purpose from ADVISING in every file",
             "expect": "refuse:purpose"},
        ],
    })

    # JCS vectors (independent of the fixture)
    vectors = [
        {"name": "key-order", "input": {"b": 1, "a": [True, None, "x"]}},
        {"name": "unicode-keys", "input": {"é": 1, "e": 2, "\U0001f600": 3, "z": 4}},
        {"name": "escapes", "input": {"s": "quote\" backslash\\ newline\n tab\t ctl\u0001 é"}},
        {"name": "nested", "input": [{"z": {"y": [3, 2, 1]}}, [], {}]},
        {"name": "integers", "input": [0, -1, 9007199254740991]},
    ]
    for vct in vectors:
        vct["canonical"] = jcs.canonicalize(vct["input"])
        vct["sha256"] = jcs.digest(vct["input"])
    write_json(exp / "jcs-vectors.json", {"vectors": vectors})

    profiles = {
        "schema_version": SCHEMA_VERSION,
        "profiles": [{
            "id": PROFILE_ID,
            "version": 1,
            "namespace": NAMESPACE,
            "profile_vocabulary": NAMESPACE["literal"] + "profile/" + PROFILE_ID + "/",
            "iri_rule": "base + ULID; versionIRI = base + ontology ULID + '/v/' + approved digest; shapes = "
                        "subject IRI + '/shape' and property shapes + '/shape/' + property ULID",
            "blank_nodes": "forbidden",
            "files": {
                "ontology.ttl": {"standard": "RDF 1.1 Turtle", "vocabularies": ["SKOS", "RDFS", "DCMI Terms"],
                                 "carries": ["identity", "labels", "aliases", "definitions", "approval",
                                             "provenance", "scoped rule descriptions", "field mappings"]},
                "declarations.ttl": {"standard": "OWL 2 declarations", "allow": [
                    "owl:Ontology", "owl:versionIRI", "owl:Class", "owl:ObjectProperty", "owl:DatatypeProperty",
                    "rdfs:subClassOf", "rdfs:subPropertyOf", "rdfs:label", "rdfs:comment", "rdfs:isDefinedBy",
                    "owl:deprecated"],
                    "exclude": ["owl:sameAs", "owl:equivalentClass", "rdfs:domain", "rdfs:range", "owl:inverseOf",
                                "owl:Restriction", "owl:imports", "owl:NamedIndividual", "scoped rules"]},
                "shapes.ttl": {"standard": "SHACL 1.0 Core", "allow": [
                    "sh:NodeShape", "sh:PropertyShape", "sh:targetClass", "sh:property", "sh:path", "sh:datatype",
                    "sh:class", "sh:minCount", "sh:maxCount", "sh:pattern"],
                    "scoped_rules": "untargeted NodeShape with purpose and dates; the caller preselects by "
                                    "purpose/date and supplies focus nodes"},
            },
            "material": ["purpose", "period", "identity", "approval", "provenance", "allowedStatus",
                         "distinctBy"],
            "refuse_on_material_loss": True,
        }],
    }
    write_json(CONTRACT / "profiles.json", profiles)

    write_requirements_lock()

    # ---- lock: inventory of every input and expected byte (the lock excludes itself)
    inventory = {}
    for base in (FIX, CONTRACT, ROOT / "offline"):
        for p in sorted(base.rglob("*")):
            if p.is_file() and p.name != "lock.json" and "__pycache__" not in p.parts:
                inventory[rel(p)] = sha256_file(p)
    lock = {
        "schema_version": SCHEMA_VERSION,
        "contract": "rel-001/v1",
        "fixture_id": FIXTURE_ID,
        "prd": "PRD 0.3.0 (docs/prd)",
        "namespace": NAMESPACE,
        "symbols": {s: ID[s] for s, _, _ in SYMBOLS},
        "digests": digests,
        "digest_rule": "SHA-256 of RFC 8785 canonical JSON of the snapshot manifest (see expected/snapshot-*.json)",
        "claim_id_rule": "clm_ + first 24 hex of SHA-256(JCS([subject, predicate, object, pin]))",
        "conflict_group_rule": "cg_ + first 16 hex of SHA-256(JCS([subject, predicate]))",
        "single_valued_predicates": sorted(SINGLE_VALUED),
        "denied": {"entry_id": "restricted-policy", "marker_sha256": hashlib.sha256(DENIED_MARKER.encode()).hexdigest()},
        "roster_sha256": {k: hashlib.sha256(roster_bytes(k)).hexdigest() for k in ("expected", "observed", "control")},
        "tools": TOOLS,
        "runtime_inputs": ["fixtures/enrollment/v1/manifest.json", "fixtures/enrollment/v1/sources/",
                           "fixtures/enrollment/v1/review/", "fixtures/enrollment/v1/revisions/",
                           "fixtures/enrollment/v1/holdout/manifest.json", "fixtures/enrollment/v1/holdout/sources/",
                           "fixtures/enrollment/v1/holdout/review/",
                           "contracts/rel-001/v1/evidence-scope.json", "contracts/rel-001/v1/steward-roster.json",
                           "contracts/rel-001/v1/review-replay.json", "contracts/rel-001/v1/profiles.json"],
        "oracle_only": ["fixtures/enrollment/v1/expected/", "contracts/rel-001/v1/oracle/"],
        "inventory": inventory,
    }
    write_json(CONTRACT / "lock.json", lock)
    print(json.dumps({"digests": digests, "files": len(inventory)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
