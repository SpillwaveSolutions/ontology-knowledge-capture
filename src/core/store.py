"""Persistent, immutable approved versions and an append-only decision log.

Layout under the state directory:

    snapshots/<digest>.json   sealed snapshots (written once, never changed)
    decisions.jsonl           one decision receipt per line, append only

Approval is derived from the log: a digest is approved when an `approved`
receipt names it. Nothing is cached in a mutable "status" field.
"""
from __future__ import annotations

import json
from pathlib import Path

from .canon import digest as canon_digest


class StoreError(RuntimeError):
    pass


class Store:
    def __init__(self, root: Path):
        self.root = Path(root)
        (self.root / "snapshots").mkdir(parents=True, exist_ok=True)
        self.log = self.root / "decisions.jsonl"
        self.log.touch(exist_ok=True)

    # snapshots
    def put(self, snap: dict) -> str:
        d = snap["digest"]
        if canon_digest(snap["manifest"]) != d:
            raise StoreError("snapshot digest does not match its manifest")
        p = self.root / "snapshots" / f"{d}.json"
        data = json.dumps(snap, sort_keys=True, ensure_ascii=False, indent=1)
        if p.exists():
            if p.read_text(encoding="utf-8") != data:
                raise StoreError("a sealed snapshot is immutable")
            return d
        p.write_text(data, encoding="utf-8")
        return d

    def get(self, d: str) -> dict:
        p = self.root / "snapshots" / f"{d}.json"
        if not p.exists():
            raise StoreError("unknown snapshot")
        snap = json.loads(p.read_text(encoding="utf-8"))
        if canon_digest(snap["manifest"]) != d:
            raise StoreError("stored snapshot fails its digest")
        return snap

    # decisions
    def record(self, receipt: dict) -> None:
        with self.log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(receipt, sort_keys=True, ensure_ascii=False) + "\n")

    def decisions(self) -> list[dict]:
        return [json.loads(x) for x in self.log.read_text(encoding="utf-8").splitlines() if x.strip()]

    def approved(self) -> list[str]:
        out = []
        for r in self.decisions():
            if r["outcome"] == "approved" and r["snapshot_digest"] not in out:
                out.append(r["snapshot_digest"])
        return out

    def is_approved(self, d: str) -> bool:
        return d in self.approved()

    def current(self) -> str | None:
        """The most recently approved digest, or None. Returns and rejections never change it."""
        a = self.approved()
        return a[-1] if a else None

    def read_approved(self, d: str | None = None) -> dict:
        """Read an approved snapshot. A request for a specific unapproved digest fails closed;
        it never falls back to another revision."""
        if d is None:
            d = self.current()
            if d is None:
                raise StoreError("snapshot-not-approved")
        if not self.is_approved(d):
            raise StoreError("snapshot-not-approved")
        return self.get(d)
