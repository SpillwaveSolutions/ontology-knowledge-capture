"""Persistent, immutable approved versions and an append-only decision log.

Layout under the state directory:

    snapshots/<digest>.json   sealed snapshots (written once, never changed)
    decisions.jsonl           one decision receipt per line, append only

Approval is derived from the log: a digest is approved when an `approved`
receipt names it. Nothing is cached in a mutable "status" field.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .canon import digest as canon_digest
from .canon import jcs, sha256_hex
from .sources import MalformedTable, parse_rows, section

DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")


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
        if not isinstance(d, str) or not DIGEST_RE.match(d):
            raise StoreError("invalid-digest")
        p = self.root / "snapshots" / f"{d}.json"
        if not p.exists():
            raise StoreError("unknown snapshot")
        snap = json.loads(p.read_text(encoding="utf-8"))
        if canon_digest(snap["manifest"]) != d:
            raise StoreError("stored snapshot fails its digest")
        check_rows(snap)
        return snap

    # decisions
    def record(self, receipt: dict) -> None:
        with self.log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(receipt, sort_keys=True, ensure_ascii=False) + "\n")

    def decisions(self) -> list[dict]:
        return [json.loads(x) for x in self.log.read_text(encoding="utf-8").splitlines() if x.strip()]

    def approved(self) -> list[str]:
        """Digests with at least one standing approval, in order of first approval.

        A later dismissal of the same review (same review_id) withdraws that approval:
        a dismissed approval fails closed."""
        standing: dict[str, str] = {}  # review_id -> digest
        order: list[str] = []
        for r in self.decisions():
            if r["outcome"] == "approved":
                standing[r["review_id"]] = r["snapshot_digest"]
                if r["snapshot_digest"] not in order:
                    order.append(r["snapshot_digest"])
            elif r["outcome"] == "refused:dismissed":
                standing.pop(r.get("review_id"), None)
        live = set(standing.values())
        return [d for d in order if d in live]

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
        snap = self.get(d)
        if snap.get("blocked"):
            # An undisposed conflict means the revision cannot be used, whatever the log says.
            raise StoreError("snapshot-blocked")
        return snap


def check_rows(snap: dict) -> None:
    """Roster rows sit beside the digest, so bind them to it through their pin: the pin
    must be one the digest covers, the kept file text must hash to its revision, and
    re-parsing the anchored section must give the stored rows exactly."""
    pins = {jcs(p) for p in snap["manifest"]["pins"]}
    for name, entry in snap.get("rows", {}).items():
        pin, text = entry.get("pin"), entry.get("source_text")
        ok = (pin is not None and jcs(pin) in pins and isinstance(text, str)
              and sha256_hex(text.encode("utf-8")) == pin["revision"])
        body = section(text, pin["anchor"]) if ok else None
        try:
            same = body is not None and parse_rows(body) == entry.get("rows")
        except MalformedTable:
            same = False
        if not same:
            raise StoreError("rows-not-bound")
