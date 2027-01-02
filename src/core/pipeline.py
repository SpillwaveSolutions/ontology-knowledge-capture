"""Glue for a revision on disk: manifest + trusted scope + review folder -> sealed snapshot."""
from __future__ import annotations

import json
from pathlib import Path

from .ingest import check_reviewable, ingest
from .snapshot import DispositionError, build_records, read_documents, seal
from .sources import GRANT_KEYS, EvidenceScope, SourceReader
from .stewards import RepeatedKey, no_duplicates
from .store import check_document


# Only these names can be in the error for a repeated key. Another one can be text from a refused source.
FIELDS = frozenset(GRANT_KEYS) | {
    "schema_version", "fixture_id", "revision_label", "ontology_id", "subjects", "entries", "refused", "reason", "ref", "id", "type", "kind",
    "entry_id", "sha256", "requested_scope", "declared_permission", "assertions", "subject", "predicate", "object", "basis", "value", "via",
    "from", "to", "event", "dispositions", "conflict_group", "credited", "excluded", "rationale"}
DISPOSITION = {"conflict_group", "subject", "predicate", "credited", "excluded", "rationale"}


class JsonError(ValueError):
    """A file that is not one JSON object with unique keys. Another reader could take it for something else."""

    def __init__(self, file: str, reason: str, **detail):
        super().__init__(reason)
        self.file, self.reason, self.detail = file, reason, detail


def parse_json(data: bytes, file: str) -> dict:
    try:
        out = json.loads(data, object_pairs_hook=no_duplicates)
        json.dumps(out, ensure_ascii=False, allow_nan=False).encode("utf-8")  # the digest needs real numbers and real characters
    except RepeatedKey as e:
        raise JsonError(file, "repeated-key", key=e.key if e.key in FIELDS else "not a field of ONKC")
    except json.JSONDecodeError as e:
        raise JsonError(file, "not-json", line=e.lineno, column=e.colno)
    except (ValueError, RecursionError):
        raise JsonError(file, "not-json")
    if not isinstance(out, dict):
        raise JsonError(file, "not-an-object")
    if _deeper_than(out, 100):  # the code that reads it is recursive
        raise JsonError(file, "too-deep")
    return out


def _deeper_than(x, levels: int) -> bool:
    parts = x.values() if isinstance(x, dict) else x if isinstance(x, list) else ()
    return levels == 0 or any(_deeper_than(p, levels - 1) for p in parts)


def load_json(p: Path) -> dict:
    return parse_json(Path(p).read_bytes(), str(p))


def given_dispositions(doc: dict, file: str) -> list[dict]:
    """The reviewer's dispositions, if each one has only the fields that the review document shows."""
    rows = doc.get("dispositions")
    if not isinstance(rows, list):
        raise JsonError(file, "wrong-shape", where="dispositions")
    for i, d in enumerate(rows):
        if not (isinstance(d, dict) and set(d) <= DISPOSITION and isinstance(d.get("rationale", ""), str)
                and all(isinstance(d.get(k), str) for k in ("conflict_group", "subject", "predicate"))
                and all(isinstance(d.get(k), list) and all(isinstance(x, str) for x in d[k]) for k in ("credited", "excluded"))):
            raise JsonError(file, "wrong-shape", where=f"dispositions[{i}]")
    return rows


def candidates_for(manifest_path: Path, fixture_root: Path, scope: EvidenceScope,
                   reader: SourceReader | None = None) -> dict:
    return ingest(load_json(manifest_path), fixture_root, scope, reader)


def records_for(cand: dict, dispositions: list[dict]) -> list[dict]:
    """build_records. If the dispositions do not fit, the error also says which sources were refused: that may be why."""
    try:
        return build_records(cand, dispositions)
    except DispositionError as e:
        e.refusals = cand["refusals"]
        raise


def seal_revision(manifest_path: Path, review_dir: Path, fixture_root: Path, scope: EvidenceScope,
                  reader: SourceReader | None = None, documents: dict[str, bytes] | None = None) -> dict:
    """Seal a revision. Its review document must be the one that ONKC renders for the same claims, or a person would
    approve something else. Only a test gives `documents`, to seal other content on purpose."""
    cand = candidates_for(manifest_path, fixture_root, scope, reader)
    check_reviewable(cand)
    disp = given_dispositions(load_json(review_dir / "dispositions.json"), str(review_dir / "dispositions.json"))
    records = records_for(cand, disp)
    docs = documents if documents is not None else read_documents(review_dir)
    snap = seal(cand, records, scope, docs)
    if documents is None:
        check_document(snap)
    snap["candidates"] = {"refusals": cand["refusals"], "conflicts": cand["conflicts"]}
    return snap
