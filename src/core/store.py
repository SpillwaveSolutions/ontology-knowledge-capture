"""Persistent, immutable approved versions and an append-only decision log.

Layout under the state directory:

    snapshots/<digest>.json   sealed snapshots (the content never changes; `scope_source` is a note)
    decisions.jsonl           one decision per line, append only
    TEST-STATE                only in a folder made for tests

Approval is worked out from the log at every read. Nothing is cached in a mutable "status" field.

- In a folder for real work, a line counts only if it is a signed decision that passes every check of core/signed.py
  against the steward list of this computer. Anyone who can write the log can add a line, so an unsigned one is ignored.
- In a folder made for tests, the receipts of the test replay count, and every answer says that its approval is a test.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from .canon import digest as canon_digest
from .canon import jcs, sha256_hex
from . import signed, stewards
from .snapshot import blocked_subjects
from .sources import MalformedTable, parse_rows, section

DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")


class StoreError(RuntimeError):
    pass


class Store:
    def __init__(self, root: Path, test: bool = False):
        """`test` makes a new folder for tests. A folder that already holds something keeps its kind."""
        self.root = Path(root)
        mark = self.root / "TEST-STATE"
        if test and not mark.exists():
            log = self.root / "decisions.jsonl"
            if any(self.root.glob("snapshots/*")) or (log.exists() and log.stat().st_size):
                raise StoreError("not-a-test-state")
            self.root.mkdir(parents=True, exist_ok=True)
            mark.write_text("Approvals in this folder come from the test replay. They are not real.\n", encoding="utf-8")
        self.test = mark.exists()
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
            if not _same(p.read_text(encoding="utf-8"), data):
                raise StoreError("a sealed snapshot is immutable")
            # The commit of the source list is a note, not content: a squash or a rebase changes it. Keep the newest, until
            # somebody approves this version. From then on, keep the one that they saw.
            if not snap.get("scope_source") or self._has_approval(d):
                return d
        new = p.with_suffix(f".{os.getpid()}.tmp")  # a crash must not leave half a version under its name
        new.write_text(data, encoding="utf-8")
        os.replace(new, p)
        return d

    def _has_approval(self, d: str) -> bool:
        """Does the log hold an approval of this version, signed or from the test replay? A return does not count."""
        for r in self.decisions():
            st = r.get("statement") if isinstance(r.get("statement"), dict) else {}
            if (r.get("snapshot_digest"), r.get("outcome")) == (d, "approved") or (st.get("snapshot_digest"), st.get("decision")) == (d, "approved"):
                return True
        return False

    def get(self, d: str) -> dict:
        if not isinstance(d, str) or not DIGEST_RE.match(d):
            raise StoreError("invalid-digest")
        p = self.root / "snapshots" / f"{d}.json"
        if not p.exists():
            raise StoreError("unknown snapshot")
        snap = json.loads(p.read_text(encoding="utf-8"))
        if canon_digest(snap["manifest"]) != d or snap.get("digest") != d:
            raise StoreError("stored snapshot fails its digest")
        check_rows(snap)
        # The digest does not cover this mark, so work it out again from the content that the digest covers.
        snap["blocked"] = sorted(blocked_subjects(snap["manifest"]["records"]))
        return snap

    # decisions
    def record(self, receipt: dict) -> None:
        with self.log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(receipt, sort_keys=True, ensure_ascii=False) + "\n")

    def decisions(self) -> list[dict]:
        return [r for r in self._lines() if r is not None]

    def _lines(self) -> list[dict | None]:
        """Each line of the log. None stands for one that is not a JSON object."""
        out = []
        for x in self.log.read_text(encoding="utf-8", errors="replace").split("\n"):
            if x.strip():
                try:
                    r = json.loads(x)
                except (ValueError, RecursionError):
                    r = None
                out.append(r if isinstance(r, dict) else None)
        return out

    def add_signed(self, rec: dict, where: dict) -> dict:
        """Add a signed decision for the pull request in `where` (repository, pr, head). Return its statement.

        `where` must come from the review source itself, with the latest commit as `head`, never from the decision."""
        if self.test:
            raise StoreError("test-state")
        try:
            st = signed.check(rec, stewards.load())
        except (signed.DecisionError, stewards.StewardError) as e:
            raise StoreError(str(e))
        if (st["repository"], st["pr"]) != (where["repository"], where["pr"]):
            raise StoreError("wrong-pull-request")
        if st["head"] != where["head"]:
            raise StoreError("stale-head")
        snap = self.get(st["snapshot_digest"])
        if st["decision"] == "approved":
            if snap["blocked"]:
                raise StoreError("snapshot-blocked")
            check_document(snap)
            check_tables(snap, st)
        if not any(r.get("statement") == st and r.get("signature") == rec["signature"] for r in self.decisions()):
            self.record(rec)
        return st

    def _signed(self) -> tuple[dict[str, dict], list[dict]]:
        """({digest: signed approval that stands}, problems). For one digest the latest decision counts. If a no has
        the same time as a yes, the no counts."""
        lines = self._lines()
        if not lines:
            return {}, []
        try:
            people = stewards.load()
        except stewards.StewardError as e:
            return {}, [{"reason": str(e)}]
        latest, problems, by_place = {}, [], {}
        for n, rec in enumerate(lines, 1):
            if rec is None:
                problems.append({"line": n, "reason": "unreadable-line"})
                continue
            try:
                st = signed.check(rec, people)
            except signed.DecisionError as e:
                p = {"line": n, "reason": str(e)}
                if str(e) == "cannot-check-signature":
                    return {}, [p]  # this line could be a no, so no yes counts until it can be checked
                if str(e) == "withdrawn":
                    p["decision_id"] = signed.decision_id(rec["statement"])
                problems.append(p)
                continue
            rank = (st["decided_at"], st["decision"] != "approved")
            place = (st["repository"], st["snapshot_digest"])
            by_place[place] = max(rank, by_place.get(place, rank))
            if st["snapshot_digest"] not in latest or rank > latest[st["snapshot_digest"]][0]:
                latest[st["snapshot_digest"]] = (rank, rec)
        yes = [r for _, r in sorted(latest.values(), key=lambda x: x[0]) if r["statement"]["decision"] == "approved"]
        if len({repository for (repository, _), (_, no) in by_place.items() if not no}) > 1:
            problems.append({"reason": "several-repositories"})
        return {r["statement"]["snapshot_digest"]: r for r in yes}, problems

    def problems(self) -> list[dict]:
        """Why lines of the log do not count. Always empty in a folder made for tests."""
        return [] if self.test else self._signed()[1]

    def standing(self, d: str) -> tuple[dict | None, dict | None]:
        """(how this digest was approved, the signed decision itself), from one reading of the log.

        The first is {"kind": "test"}, or who signed it and where, or None if the digest is not approved. The second is
        None for a test."""
        if self.test:
            return ({"kind": "test"} if d in self._replayed() else None), None
        rec = self._signed()[0].get(d)
        return (signed.summary(rec["statement"]), rec) if rec else (None, None)

    def approval(self, d: str) -> dict | None:
        return self.standing(d)[0]

    def approved(self) -> list[str]:
        """Digests with a standing approval, the oldest approval first."""
        return self._replayed() if self.test else list(self._signed()[0])

    def _replayed(self) -> list[str]:
        """Digests with at least one standing approval from the test replay, in order of first approval.

        A later dismissal of the same review (same review_id) withdraws that approval:
        a dismissed approval fails closed."""
        standing: dict[str, str] = {}  # review_id -> digest
        order: list[str] = []
        for r in self.decisions():
            if r.get("outcome") == "approved":
                standing[r["review_id"]] = r["snapshot_digest"]
                if r["snapshot_digest"] not in order:
                    order.append(r["snapshot_digest"])
            elif r.get("outcome") == "refused:dismissed":
                standing.pop(r.get("review_id"), None)
        live = set(standing.values())
        return [d for d in order if d in live]

    def is_approved(self, d: str) -> bool:
        return d in self.approved()

    def current(self) -> str | None:
        """The most recently approved digest, or None. Returns and rejections never change it.

        None too if the approvals are for more than one repository: a version of another project could be the latest."""
        if self.test:
            a = self._replayed()
        else:
            found, problems = self._signed()
            a = [] if {"reason": "several-repositories"} in problems else list(found)
        return a[-1] if a else None

    def read_approved(self, d: str | None = None) -> dict:
        return self.read(d)[0]

    def read(self, d: str | None = None) -> tuple[dict, dict]:
        """Read an approved snapshot, with how it was approved. A request for a specific unapproved digest fails closed;
        it never falls back to another revision."""
        if d is None:
            d = self.current()
            if d is None:
                raise StoreError("snapshot-not-approved")
        approval, rec = self.standing(d)
        if approval is None:
            raise StoreError("snapshot-not-approved")
        snap = self.get(d)
        if snap.get("blocked"):
            # An undisposed conflict means the revision cannot be used, whatever the log says.
            raise StoreError("snapshot-blocked")
        if rec:
            check_document(snap)
            check_tables(snap, rec["statement"])
        return snap, approval


def _same(old: str, new: str) -> bool:
    """Do two stored snapshots hold the same version?"""
    try:
        a, b = ({k: v for k, v in json.loads(x).items() if k != "scope_source"} for x in (old, new))
    except (ValueError, AttributeError):  # a damaged file
        return False
    return a == b


def check_document(snap: dict) -> None:
    """A person approves the review document, so it must be the one that ONKC writes for these claims."""
    from views.render import render
    want = [x["sha256"] for x in snap["manifest"]["documents"] if x["path"] == "review/ontology.md"]
    if want != [sha256_hex(render(snap["manifest"]["records"]).encode("utf-8"))]:
        raise StoreError("review-text-mismatch")


def check_tables(snap: dict, st: dict) -> None:
    """The row tables sit beside the digest. The signed decision names them, so that none can be removed or added."""
    if signed.tables_digest(snap) != st["tables_digest"]:
        raise StoreError("tables-changed")


def check_rows(snap: dict) -> None:
    """Roster rows sit beside the digest, so bind them to it through their pin: the pin
    must be one the digest covers, the kept file text must hash to its revision, and
    re-parsing the anchored section must give the stored rows exactly."""
    pins = {jcs(p) for p in snap["manifest"]["pins"]}
    if not isinstance(snap.get("rows"), dict):
        raise StoreError("rows-not-bound")
    for name, entry in snap["rows"].items():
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
