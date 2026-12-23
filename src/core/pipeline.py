"""Glue for a revision on disk: manifest + trusted scope + review folder -> sealed snapshot."""
from __future__ import annotations

import json
from pathlib import Path

from .ingest import NoEvidence, ingest
from .snapshot import build_records, read_documents, seal
from .sources import EvidenceScope, SourceReader


def load_json(p: Path) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def candidates_for(manifest_path: Path, fixture_root: Path, scope: EvidenceScope,
                   reader: SourceReader | None = None) -> dict:
    return ingest(load_json(manifest_path), fixture_root, scope, reader)


def seal_revision(manifest_path: Path, review_dir: Path, fixture_root: Path, scope: EvidenceScope,
                  reader: SourceReader | None = None, documents: dict[str, bytes] | None = None) -> dict:
    cand = candidates_for(manifest_path, fixture_root, scope, reader)
    if not cand["claims"]:
        raise NoEvidence(cand["refusals"])
    disp = load_json(review_dir / "dispositions.json")["dispositions"]
    records = build_records(cand, disp)
    docs = documents if documents is not None else read_documents(review_dir)
    snap = seal(cand, records, scope, docs)
    snap["candidates"] = {"refusals": cand["refusals"], "conflicts": cand["conflicts"]}
    return snap
