"""ingest(manifest) -> candidate claims, conflict groups, refusals and pins."""
from __future__ import annotations

from pathlib import Path

from .canon import digest, jcs
from .sources import EvidenceScope, Refusal, SourceReader, table, open_pinned, parse_rows, pin_of

# Predicates that hold one value per subject. Distinct values on one subject form a conflict group.
SINGLE_VALUED = frozenset({
    "label", "definition", "purpose", "validFrom", "validTo", "allowedStatus", "distinctBy", "statusBy",
    "appliesTo", "domain", "range", "datatype", "minCount", "maxCount", "field", "conceptOf", "instanceOf",
})
PREDICATES = SINGLE_VALUED | {"alias", "relatesTo", "transition", "subClassOf", "subPropertyOf", "deprecated"}


def claim_id(subject: str, predicate: str, obj: dict, pin: dict) -> str:
    return "clm_" + digest([subject, predicate, obj, pin])[:24]


def conflict_group_id(subject: str, predicate: str) -> str:
    return "cg_" + digest([subject, predicate])[:16]


class InvalidClaims(ValueError):
    """A granted source has a claim that cannot be used. Leaving it out could hide a conflict from the reviewer."""

    def __init__(self, refusals: list[dict]):
        self.refusals = refusals
        super().__init__("a claim is invalid")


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
    bad = [r for r in candidates["refusals"] if r["reason"] in ("invalid-value", "unknown-predicate")]
    if bad:
        raise InvalidClaims(bad)
    if not candidates["claims"]:
        raise NoEvidence(candidates["refusals"])


def valid_transition(obj: dict) -> bool:
    v = obj.get("value")
    return isinstance(v, dict) and all(isinstance(v.get(k), str) for k in ("from", "to", "event"))


ID_VALUED = frozenset({"conceptOf", "subClassOf", "subPropertyOf", "appliesTo", "statusBy", "distinctBy", "domain", "range",
                       "instanceOf", "relatesTo"})


def valid_object(predicate: str, obj) -> bool:
    if not isinstance(obj, dict):
        return False
    if predicate in ID_VALUED:
        return isinstance(obj.get("id"), str)
    return "value" in obj and VALID.get(predicate, bool)(obj)


VALID = {"allowedStatus": valid_status_set, "transition": valid_transition}


def ingest(manifest: dict, fixture_root: Path, scope: EvidenceScope, reader: SourceReader | None = None,
           drafted_by: str = "extractor") -> dict:
    """Admit every authorized, pinned assertion as a candidate claim.

    Entry order does not matter: claim IDs hash the claim and its pin, and every
    list in the result is sorted. A refused entry contributes nothing except a safe
    refusal record.
    """
    reader = reader or SourceReader()
    if manifest.get("schema_version") != 1:
        raise ValueError("unsupported manifest schema_version")
    claims: dict[str, dict] = {}
    refusals, pins, rows, scopes = [], {}, {}, set()
    for entry in manifest["entries"]:
        try:
            text, body = open_pinned(entry, fixture_root, scope, reader, with_text=True)
            if entry["kind"] == "rows" and table(body) is None:
                raise Refusal("no-table", entry)
        except Refusal as r:
            refusals.append(r.record())
            continue
        pin = pin_of(entry)
        pins[jcs(pin)] = pin
        scopes.add(entry["requested_scope"])
        if entry["kind"] == "rows":
            # The file text travels with the rows so a store can re-check them against the
            # pinned revision, which the snapshot digest covers.
            rows[entry["entry_id"]] = {"pin": pin, "rows": parse_rows(body), "source_text": text}
        for a in entry["assertions"]:
            if a["predicate"] not in PREDICATES:
                refusals.append({"entry_id": entry["entry_id"], "reason": "unknown-predicate",
                                 "predicate": a["predicate"], "subject": a["subject"],
                                 "ref": "ref_" + digest([a["subject"], a["predicate"]])[:16]})
                continue
            if not valid_object(a["predicate"], a["object"]):
                refusals.append({"entry_id": entry["entry_id"], "reason": "invalid-value", "predicate": a["predicate"],
                                 "subject": a["subject"], "ref": "ref_" + digest([a["subject"], a["predicate"]])[:16]})
                continue
            cid = claim_id(a["subject"], a["predicate"], a["object"], pin)
            claims[cid] = {
                "id": cid, "subject": a["subject"], "predicate": a["predicate"], "object": a["object"],
                "basis": a["basis"], "status": "candidate", "scope": entry["requested_scope"], "pin": pin,
                "drafted_by": drafted_by, "conflict_group": None,
            }
    groups: dict = {}
    for c in claims.values():
        groups.setdefault((c["subject"], c["predicate"]), []).append(c)
    conflicts = []
    for (s, p), cs in sorted(groups.items()):
        if p in SINGLE_VALUED and len({jcs(c["object"]) for c in cs}) > 1:
            gid = conflict_group_id(s, p)
            for c in cs:
                c["conflict_group"] = gid
            conflicts.append({"id": gid, "subject": s, "predicate": p, "claims": sorted(c["id"] for c in cs)})
    if len(scopes) > 1:
        raise ValueError("one ingest must use one requested scope")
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
