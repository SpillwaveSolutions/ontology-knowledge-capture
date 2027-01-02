"""ingest(manifest) -> candidate claims, conflict groups, refusals and pins."""
from __future__ import annotations

import datetime as _dt
import re
from pathlib import Path

from .canon import digest, jcs
from .sources import GRANT_KEYS, REASONS, EvidenceScope, MalformedTable, Refusal, SourceReader, open_pinned, pin_of, table

# Predicates that hold one value per subject. Distinct values on one subject form a conflict group.
SINGLE_VALUED = frozenset({
    "label", "definition", "purpose", "validFrom", "validTo", "allowedStatus", "distinctBy", "statusBy",
    "appliesTo", "domain", "range", "datatype", "minCount", "maxCount", "field", "conceptOf", "instanceOf",
})
PREDICATES = SINGLE_VALUED | {"alias", "relatesTo", "transition", "subClassOf", "subPropertyOf", "deprecated", "replaces"}


TYPES = frozenset({"OntologyConcept", "Property", "BusinessRule"})
BASES = ("observed", "inferred")
KINDS = frozenset({"class", "concept", "object", "datatype", "individual", "rule"})


def claim_id(subject: str, predicate: str, obj: dict, pin: dict) -> str:
    return "clm_" + digest([subject, predicate, obj, pin])[:24]


def conflict_group_id(subject: str, predicate: str) -> str:
    return "cg_" + digest([subject, predicate])[:16]


class InvalidClaims(ValueError):
    """A granted source has a claim that cannot be used. Leaving it out could hide a conflict from the reviewer."""

    def __init__(self, refusals: list[dict]):
        self.refusals = refusals
        super().__init__("a claim is invalid")


class ManifestError(ValueError):
    """The manifest is not one that ONKC can read. `where` names the place, never its content."""

    def __init__(self, reason: str, where: str = ""):
        super().__init__(reason)
        self.where = where


class NoEvidence(ValueError):
    """No claim was admitted, so there is nothing to review or seal."""

    def __init__(self, refusals: list[dict]):
        self.refusals = refusals
        super().__init__("no claim was admitted")


def valid_status_set(obj: dict) -> bool:
    """A list of text values. Table cells are text, so the number 3 would match no row."""
    v = obj.get("value")
    return isinstance(v, list) and bool(v) and all(isinstance(x, str) for x in v)


def check_reviewable(candidates: dict) -> None:
    """Raise if a review document of these candidates would be empty or would leave a claim out."""
    bad = [r for r in candidates["refusals"] if r["reason"] in ("invalid-value", "unknown-predicate", "replaces-loop")]
    if bad:
        raise InvalidClaims(bad)
    if not candidates["claims"]:
        raise NoEvidence(candidates["refusals"])


def valid_transition(obj: dict) -> bool:
    v = obj.get("value")
    return isinstance(v, dict) and all(isinstance(v.get(k), str) for k in ("from", "to", "event"))  # the document shows other parts too


ID_VALUED = frozenset({"conceptOf", "subClassOf", "subPropertyOf", "appliesTo", "statusBy", "distinctBy", "domain", "range",
                       "instanceOf", "relatesTo", "replaces"})


ID_RE = re.compile(r"[A-Za-z0-9_-]{1,64}")


def valid_object(predicate: str, obj) -> bool:
    """Only the fields that the review document shows. Another one could change an answer without the reviewer seeing it."""
    if not isinstance(obj, dict):
        return False
    if predicate in ID_VALUED:
        names = {"id", "via"} if predicate == "relatesTo" and "via" in obj else {"id"}
        return set(obj) == names and all(isinstance(v, str) and ID_RE.fullmatch(v) for v in obj.values())
    return set(obj) == {"value"} and VALID.get(predicate, valid_text)(obj)


def valid_text(obj: dict) -> bool:
    return isinstance(obj["value"], str) and bool(obj["value"])


def valid_date(obj: dict) -> bool:
    try:
        return str(_dt.date.fromisoformat(obj["value"])) == obj["value"]
    except (TypeError, ValueError):
        return False


VALID = {"allowedStatus": valid_status_set, "transition": valid_transition, "validFrom": valid_date, "validTo": valid_date,
         "minCount": lambda o: type(o["value"]) is int, "maxCount": lambda o: type(o["value"]) is int,
         "deprecated": lambda o: isinstance(o["value"], (bool, str))}


def loops(claims) -> set[str]:
    """Rules that replace themselves, directly or through other rules."""
    older: dict = {}
    for c in claims:
        if c["predicate"] == "replaces":
            older.setdefault(c["subject"], set()).add(c["object"]["id"])
    out = set()
    for start in older:
        seen, todo = set(), set(older[start])
        while todo:
            i = todo.pop()
            if i not in seen:
                seen.add(i)
                todo |= older.get(i, set())
        if start in seen:
            out.add(start)
    return out


def conflict_groups(claims) -> list[dict]:
    """Claims that give one subject more than one value where only one can hold."""
    groups: dict = {}
    for c in claims:
        groups.setdefault((c["subject"], c["predicate"]), []).append(c)
    return [{"id": conflict_group_id(s, p), "subject": s, "predicate": p, "claims": sorted(c["id"] for c in cs)}
            for (s, p), cs in sorted(groups.items()) if p in SINGLE_VALUED and len({jcs(c["object"]) for c in cs}) > 1]


def read_entry(entry: dict, fixture_root: Path, scope: EvidenceScope, reader: SourceReader) -> tuple[str, list[dict]]:
    """(whole file text, rows) of an entry that ONKC can use, or raise Refusal."""
    text, body = open_pinned(entry, fixture_root, scope, reader, with_text=True)
    try:
        found = table(body) if entry["kind"] == "rows" else []
    except MalformedTable:
        raise Refusal("malformed-table", entry)
    if found is None:
        raise Refusal("no-table", entry)
    return text, found


def refused_before(manifest: dict) -> list[dict]:
    """The sources that `prepare` left out of this folder. Only its manifests, version 2, have this list."""
    version, refused = manifest.get("schema_version"), manifest.get("refused")
    if type(version) is not int or version not in (1, 2):
        raise ManifestError("unsupported-version")
    if version == 1 and "refused" not in manifest:
        return []
    if version == 1 or not isinstance(refused, list) or not all(map(_refused_row, refused)):
        raise ManifestError("invalid-refused-list")
    return [dict(r) for r in refused]


def _refused_row(r) -> bool:
    """The form that Refusal.record writes. The entry ID is the only free text."""
    return (isinstance(r, dict) and set(r) == {"entry_id", "reason", "ref"} and isinstance(r["entry_id"], (str, type(None)))
            and isinstance(r["reason"], str) and r["reason"] in REASONS and isinstance(r["ref"], str) and bool(re.fullmatch("ref_[0-9a-f]{16}", r["ref"])))


def check_manifest(m: dict, scope: EvidenceScope) -> None:
    """Raise if a field that ONKC reads is missing or of the wrong type. A refused entry can lack fields."""
    def need(ok: bool, where: str) -> None:
        if not ok:
            raise ManifestError("wrong-shape", where)

    def text(d: dict, *keys: str) -> bool:
        return isinstance(d, dict) and all(isinstance(d.get(k), str) for k in keys)

    refused_before(m)
    need(text(m, "ontology_id"), "ontology_id")
    for k in ("subjects", "entries"):
        need(isinstance(m.get(k), list), k)
    for i, s in enumerate(m["subjects"]):
        need(text(s, "id", "type") and s["type"] in TYPES and "kind" in s, f"subjects[{i}]")
    for i, e in enumerate(m["entries"]):
        at = f"entries[{i}]"
        need(isinstance(e, dict) and isinstance(e.get("entry_id"), (str, type(None))), at)
        need(text(e, *(k for k in GRANT_KEYS if e.get(k) is not None)), at)
        if not scope.allows(e):
            continue
        need(text(e, "entry_id", "sha256", "kind", "requested_scope") and isinstance(e.get("assertions"), list), at)
        for n, a in enumerate(e["assertions"]):
            need(text(a, "subject", "predicate", "basis") and a["basis"] in BASES and "object" in a, f"{at}.assertions[{n}]")


def ingest(manifest: dict, fixture_root: Path, scope: EvidenceScope, reader: SourceReader | None = None,
           drafted_by: str = "extractor") -> dict:
    """Admit every authorized, pinned assertion as a candidate claim.

    Entry order does not matter: claim IDs hash the claim and its pin, and every
    list in the result is sorted. A refused entry contributes nothing except a safe
    refusal record.
    """
    reader = reader or SourceReader()
    check_manifest(manifest, scope)
    claims: dict[str, dict] = {}
    refusals, pins, rows, scopes = refused_before(manifest), {}, {}, set()
    rules = {s["id"] for s in manifest["subjects"] if s["kind"] == "rule"}
    for entry in manifest["entries"]:
        try:
            text, found = read_entry(entry, fixture_root, scope, reader)
        except Refusal as r:
            refusals.append(r.record())
            continue
        pin = pin_of(entry, text)
        pins[jcs(pin)] = pin
        scopes.add(entry["requested_scope"])
        if entry["kind"] == "rows":
            # The file text travels with the rows so a store can re-check them against the
            # pinned revision, which the snapshot digest covers.
            rows[entry["entry_id"]] = {"pin": pin, "rows": found, "source_text": text}
        for a in entry["assertions"]:
            if a["predicate"] not in PREDICATES:
                refusals.append({"entry_id": entry["entry_id"], "reason": "unknown-predicate",
                                 "predicate": a["predicate"], "subject": a["subject"],
                                 "ref": "ref_" + digest([a["subject"], a["predicate"]])[:16]})
                continue
            if not valid_object(a["predicate"], a["object"]) or (
                    a["predicate"] == "replaces" and not {a["subject"], a["object"]["id"]} <= rules):
                refusals.append({"entry_id": entry["entry_id"], "reason": "invalid-value", "predicate": a["predicate"],
                                 "subject": a["subject"], "ref": "ref_" + digest([a["subject"], a["predicate"]])[:16]})
                continue
            cid = claim_id(a["subject"], a["predicate"], a["object"], pin)
            claims[cid] = {
                "id": cid, "subject": a["subject"], "predicate": a["predicate"], "object": a["object"],
                "basis": a["basis"], "status": "candidate", "scope": entry["requested_scope"], "pin": pin,
                "drafted_by": drafted_by, "conflict_group": None,
            }
    ids = [s["id"] for s in manifest["subjects"]]
    for i in sorted({i for i in ids if ids.count(i) > 1 or not ID_RE.fullmatch(i)}):
        refusals.append({"entry_id": None, "reason": "invalid-value", "predicate": "id", "subject": i, "ref": "ref_" + digest([i, "id"])[:16]})
    for s in manifest["subjects"]:
        if not isinstance(s["kind"], str) or s["kind"] not in KINDS:
            refusals.append({"entry_id": None, "reason": "invalid-value", "predicate": "kind", "subject": s["id"],
                             "ref": "ref_" + digest([s["id"], "kind"])[:16]})
    for i in loops(claims.values()):
        refusals.append({"entry_id": None, "reason": "replaces-loop", "predicate": "replaces", "subject": i,
                         "ref": "ref_" + digest([i, "replaces"])[:16]})
    conflicts = conflict_groups(claims.values())
    group_of = {i: g["id"] for g in conflicts for i in g["claims"]}
    for c in claims.values():
        c["conflict_group"] = group_of.get(c["id"])
    if len(scopes) > 1:
        raise ManifestError("several-requested-scopes", "entries")
    return {
        "envelope": "onkc.candidates/1",
        "ontology_id": manifest["ontology_id"],
        "subjects": sorted(manifest["subjects"], key=lambda s: s["id"]),
        "claims": sorted(claims.values(), key=lambda c: c["id"]),
        "conflicts": conflicts,
        "refusals": sorted(refusals, key=lambda r: (r["entry_id"] or "", r["reason"])),
        "pins": sorted(pins.values(), key=jcs),
        "rows": rows,
        "requested_scope": next(iter(scopes)) if scopes else None,
    }
