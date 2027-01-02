"""Records, conflict dispositions and the approval digest.

The digest is SHA-256 of RFC 8785 canonical JSON of the snapshot manifest:
schema version, ontology ID, semantic records (sorted by ID, claims by claim ID),
authorized source pins, scope, and the path and byte hash of every review-visible
document. It leaves out the digest itself, version labels, review events, exports
and receipts, so nothing it covers can depend on it.
"""
from __future__ import annotations

from pathlib import Path

from .canon import digest, jcs, sha256_hex
from .ingest import ID_RE, KINDS, PREDICATES, ManifestError, claim_id, conflict_groups, valid_object


class DispositionError(ValueError):
    pass


def apply_dispositions(candidates: dict, dispositions: list[dict]) -> dict:
    """Validate the reviewer's conflict dispositions against the conflict groups.

    Returns {group_id: disposition}. A disposition must name exactly the claims
    of its group, split into credited and excluded, with a rationale.
    """
    groups = {g["id"]: g for g in candidates["conflicts"]}
    out = {}
    for i, d in enumerate(dispositions):
        g = groups.get(d["conflict_group"])
        if d["conflict_group"] in out:
            raise DispositionError(f"dispositions[{i}] is the second one for its conflict group")
        if g is None:
            raise DispositionError(f"dispositions[{i}] names an unknown conflict group")
        if d["subject"] != g["subject"] or d["predicate"] != g["predicate"]:
            raise DispositionError(f"disposition does not match group {g['id']}")
        if len(set(d["credited"])) < len(d["credited"]) or len(set(d["excluded"])) < len(d["excluded"]):
            raise DispositionError(f"dispositions[{i}] names a claim twice")
        named = set(d["credited"]) | set(d["excluded"])
        if named != set(g["claims"]) or set(d["credited"]) & set(d["excluded"]):
            raise DispositionError(f"disposition must split group {g['id']} exactly")
        # A conflict is about one value, so crediting two different ones settles nothing.
        kept = {jcs(c["object"]) for c in candidates["claims"] if c["id"] in d["credited"]}
        if not kept:
            raise DispositionError(f"disposition must credit a value of group {g['id']}")
        if len(kept) > 1:
            raise DispositionError(f"disposition must credit one value of group {g['id']}, not {len(kept)}")
        if not d.get("rationale", "").strip():
            raise DispositionError("a disposition needs a rationale")
        out[g["id"]] = d
    return out


def build_records(candidates: dict, dispositions: list[dict]) -> list[dict]:
    disp = apply_dispositions(candidates, dispositions)
    recs = {s["id"]: {"id": s["id"], "type": s["type"], "kind": s["kind"], "claims": [], "dispositions": []}
            for s in candidates["subjects"]}
    for c in candidates["claims"]:
        if c["subject"] not in recs:
            raise ManifestError("claim-without-record", f"{c['pin']['source_id']}#{c['pin']['anchor']}")
        recs[c["subject"]]["claims"].append(c)
    for d in disp.values():
        recs[d["subject"]]["dispositions"].append(d)
    for r in recs.values():
        r["claims"].sort(key=lambda c: c["id"])
        r["dispositions"].sort(key=lambda d: d["conflict_group"])
    return [recs[k] for k in sorted(recs)]


def snapshot_manifest(candidates: dict, records: list[dict], scope, documents: dict[str, bytes]) -> dict:
    return {
        "schema_version": 1,
        "ontology_id": candidates["ontology_id"],
        "records": records,
        "pins": candidates["pins"],
        "scope": {"scope_id": scope.scope_id, "actor": scope.actor,
                  "requested_scope": candidates["requested_scope"]},
        "documents": [{"path": p, "sha256": sha256_hex(b)} for p, b in sorted(documents.items())],
    }


def seal(candidates: dict, records: list[dict], scope, documents: dict[str, bytes]) -> dict:
    """Return the sealed snapshot envelope: manifest plus digest and blocking conflicts."""
    m = snapshot_manifest(candidates, records, scope, documents)
    blocked = blocked_subjects(records)
    return {"envelope": "onkc.snapshot/1", "digest": digest(m), "manifest": m,
            "blocked": sorted(blocked), "rows": candidates.get("rows", {})}


def blocked_subjects(records: list[dict]) -> set[str]:
    """Subjects with an open conflict cannot be used. This works the conflicts out again from the values of the claims,
    and does not trust the marks: a record counts as settled only if its marks and dispositions are the ones that ONKC
    itself writes for these claims."""
    ids = [r["id"] for r in records]
    return {r["id"] for r in records if ids.count(r["id"]) > 1 or not _settled(r)}


CLAIM = {"id", "subject", "predicate", "object", "basis", "status", "scope", "pin", "drafted_by", "conflict_group"}


def _settled(record: dict) -> bool:
    claims, given = record["claims"], record["dispositions"]
    if not isinstance(record["kind"], str) or record["kind"] not in KINDS or not ID_RE.fullmatch(record["id"]) or any(
            set(c) != CLAIM or c["predicate"] not in PREDICATES or not valid_object(c["predicate"], c["object"])
            or c["id"] != claim_id(c["subject"], c["predicate"], c["object"], c["pin"]) for c in claims):
        return False
    groups = conflict_groups(claims)
    group_of = {i: g["id"] for g in groups for i in g["claims"]}
    if any(c["subject"] != record["id"] or c["status"] != "candidate" or c["conflict_group"] != group_of.get(c["id"]) for c in claims):
        return False
    try:
        done = apply_dispositions({"claims": claims, "conflicts": groups}, given)
    except DispositionError:
        return False
    return len(given) == len(done) == len(groups)


def effective_claims(record: dict) -> list[dict]:
    excluded = {x for d in record["dispositions"] for x in d["excluded"]}
    return [c for c in record["claims"] if c["id"] not in excluded and c["status"] != "deprecated"]


def values(record: dict, predicate: str) -> list:
    seen, out = set(), []
    for c in effective_claims(record):
        if c["predicate"] == predicate and jcs(c["object"]) not in seen:
            seen.add(jcs(c["object"]))
            out.append(c["object"])
    return out


def value(record: dict, predicate: str):
    v = values(record, predicate)
    if len(v) > 1:
        raise ValueError(f"{record['id']} has {len(v)} values for {predicate}")
    return v[0] if v else None


def read_documents(review_dir: Path) -> dict[str, bytes]:
    return {"review/ontology.md": (review_dir / "ontology.md").read_bytes()}
