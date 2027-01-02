"""Persistent, immutable approved versions and an append-only decision log.

Layout under the state directory:

    snapshots/<digest>.json   sealed snapshots (the content never changes; `scope_source` is a note)
    decisions.jsonl           one decision per line, append only
    TEST-STATE                only in a folder made for tests

Approval is worked out from the log at every read. Nothing is cached in a mutable "status" field.

- In a folder for real work, an accepted record in Git approves a version (core/records.py). The log does not count.
- If Touch ID is required, a record approves nothing. Then a line of the log counts if it is a signed decision that passes
  every check of core/signed.py against the steward list of this computer. An unsigned line is ignored.
  Touch ID is required if this computer has a steward list that does not exempt the ontology, if the project asks for it in
  a policy file, or if the log already holds a signed decision. Each of them is enough. Only the steward list is
  protected from a program that runs as the user.
- In a folder made for tests, the receipts of the test replay count, and every answer says that its approval is a test.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from views.render import render

from .canon import digest as canon_digest
from .canon import jcs, sha256_hex
from . import records, signed, stewards
from .snapshot import blocked_subjects
from .sources import MalformedTable, parse_rows, section

DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")


class StoreError(RuntimeError):
    pass


class Store:
    def __init__(self, root: Path, test: bool = False, project: Path | None = None):
        """`test` makes a new folder for tests. A folder that already holds something keeps its kind.

        `project` is a folder in the Git repository with the approval records. Without it, the one that holds `root`."""
        self.root, self.project = Path(root), Path(project or root)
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
        """Is there an approval of this version: a record, a signed one or one from the test replay? A return does not count."""
        for r in self.decisions():
            st = r.get("statement") if isinstance(r.get("statement"), dict) else {}
            if (r.get("snapshot_digest"), r.get("outcome")) == (d, "approved") or (st.get("snapshot_digest"), st.get("decision")) == (d, "approved"):
                return True
        try:
            return records.Project(self.project).records()[0].get(d, {}).get("status") == "accepted"
        except records.RecordError:
            return False

    def get(self, d: str) -> dict:
        if not isinstance(d, str) or not DIGEST_RE.match(d):
            raise StoreError("invalid-digest")
        p = self.root / "snapshots" / f"{d}.json"
        if not p.exists():
            raise StoreError("unknown snapshot")
        try:
            snap = json.loads(p.read_text(encoding="utf-8"))
            if canon_digest(snap["manifest"]) != d or snap.get("digest") != d:
                raise StoreError("stored-snapshot-fails-its-digest")
            check_rows(snap)
            # The digest does not cover this mark, so work it out again from the content that the digest covers.
            snap["blocked"] = sorted(blocked_subjects(snap["manifest"]["records"]))
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
            raise StoreError("stored-snapshot-not-readable")  # a damaged file must not stop the answer for another version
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

    def _signed(self, lines: list) -> tuple[dict[str, dict], list[dict]]:
        """({digest: signed approval that stands}, problems). For one digest the latest decision counts. If a no has
        the same time as a yes, the no counts."""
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

    def _touch(self, lines: list) -> tuple[str | None, dict | None]:
        """(why each version needs a signature, or None; the steward list, or None if it was not needed or this computer
        never had one). Without a reason, a list names the ontologies for which a record is enough. Raises StewardError if the
        list is lost or cannot be used."""
        if any(r is None or {"statement", "signature"} & set(r) or r.get("envelope") == signed.ENVELOPE for r in lines):
            return "signed-decisions-in-the-log", None
        people = stewards.here()
        if records.policies(self.root, self.project):
            return "approval-policy", None
        if people and not people["record_is_enough"]:
            return "steward-list", None
        return None, people

    def touch_required(self, ontology_id: str) -> str | None:
        """Why this ontology needs a signature here, or None if an accepted record is enough."""
        reason, people = self._touch(self._lines())
        return reason or ("steward-list" if people and ontology_id not in people["record_is_enough"] else None)

    def approvals(self) -> "Approvals":
        """Every approval that stands, from one reading of the log and of the current commit."""
        if self.test:
            a = self._replayed()
            return Approvals({d: {"kind": "test"} for d in a}, [], a[-1] if a else None)
        lines = self._lines()
        try:
            project, (found, problems) = (p := records.Project(self.project)), p.records()
        except records.RecordError as e:
            project, found, problems = None, {}, [{"reason": str(e)}]
        try:
            reason, people = self._touch(lines)
        except stewards.StewardError as e:
            return Approvals({}, [{"reason": str(e)}])
        if reason:
            return self._by_signature(lines, reason, found)
        problems += [{"line": n, "reason": "not-signed"} for n, _ in enumerate(lines, 1)]
        good, unusable = {}, []
        for d, rec in sorted(found.items(), key=lambda x: (x[1]["decided_at"], x[0])):
            why = None
            if rec["status"] != "accepted":
                why = f"status-{rec['status']}"
            elif people and d in people["withdrawn"]:
                why = "withdrawn"
            elif people and rec["ontology_id"] not in people["record_is_enough"]:
                why = "touch-id-required"
            if why:
                problems.append(_problem(rec, why))
            elif why := self._unusable(rec):
                unusable.append(rec | {"why": why})
            else:
                good[d] = {"kind": "record", "project": project, "record": rec}
        current, newest_lost, more = _latest([x["record"] for x in good.values()], unusable)
        return Approvals(good, problems + more, current, {r["snapshot_digest"]: r["why"] for r in unusable}, newest_lost)

    def _by_signature(self, lines: list, reason: str, found: dict) -> "Approvals":
        good, problems = self._signed(lines)
        several = {"reason": "several-repositories"} in problems
        problems = [p for f in records.policies(self.root, self.project) if (p := records.policy_problem(f))] + problems
        # A record does nothing here. Say so, or the steward would think that it accepted a version or took a signature back.
        problems += [_problem(r, "touch-id-required") for d, r in found.items() if good and (d in good) != (r["status"] == "accepted")]
        newest = list(good)[-1] if good and not several else None
        unusable = {d: why for d, r in good.items() if (why := self._unusable(r["statement"]))}
        problems += [{"snapshot_digest": d, "reason": why, "decided_at": good[d]["statement"]["decided_at"]} for d, why in unusable.items()
                     if why != "not-sealed-here" or d == newest]
        if not good:
            problems.append({"reason": "touch-id-required", "because": reason})
        try:
            stewards.load()
        except stewards.StewardError as e:
            problems += [] if {"reason": str(e)} in problems else [{"reason": str(e)}]
        return Approvals({d: {"kind": "signed", **r} for d, r in good.items() if d not in unusable}, problems,
                         None if newest in unusable else newest, unusable, newest if newest in unusable else None)

    def _unusable(self, decision: dict) -> str | None:
        """Why the version of this record or signed statement cannot be used, or None."""
        if not (self.root / "snapshots" / f"{decision['snapshot_digest']}.json").exists():
            return "not-sealed-here"
        try:
            snap = self.get(decision["snapshot_digest"])
            check_usable(snap, decision)
        except StoreError as e:
            return str(e).replace(" ", "-")
        # A signed statement does not name the ontology.
        return None if decision.get("ontology_id", snap["manifest"].get("ontology_id")) == snap["manifest"].get("ontology_id") else "record-for-another-ontology"

    def problems(self, d: str | None = None) -> list[dict]:
        """Why records, or lines of the log, do not count. Always empty in a folder made for tests.

        With `d`, or if there is nothing at all, also say that there is no record."""
        return [] if self.test else self.approvals().explain(d)

    def standing(self, d: str) -> tuple[dict | None, dict | None]:
        return self.approvals().standing(d)

    def approval(self, d: str) -> dict | None:
        return self.standing(d)[0]

    def approved(self) -> list[str]:
        """Digests with a standing approval, the oldest approval first."""
        return list(self.approvals().found)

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

        None too if it is not clear which one is the latest, or if the newest accepted one cannot be used."""
        return self.approvals().current

    def read_approved(self, d: str | None = None) -> dict:
        return self.read(d)[0]

    def read(self, d: str | None = None) -> tuple[dict, dict]:
        """(approved snapshot, how it was approved)."""
        return self.answer(d)[:2]

    def answer(self, d: str | None = None) -> tuple[dict, dict, list[dict]]:
        """(approved snapshot, how it was approved, what may be newer but does not count). A request for a specific unapproved
        digest fails closed; it never falls back to another revision."""
        a = self.approvals()
        notice = a.notice() if d is None else []
        if d is None:  # an empty text is a mistake of the caller, not a request for the current version
            d = a.current or a.newest_lost
        if d in a.unusable:
            raise StoreError(a.unusable[d])
        approval, proof = a.standing(d)
        if approval is None:
            raise StoreError("snapshot-not-approved")
        snap = self.get(d)
        check_usable(snap, proof and decided(proof))
        return snap, approval, notice


@dataclass
class Approvals:
    """One reading of everything that approves a version."""
    found: dict  # {digest: the signed decision or the record}, the oldest first
    problems: list
    current: str | None = None
    unusable: dict = field(default_factory=dict)  # {digest with an accepted record: why the version cannot be used}
    newest_lost: str | None = None  # the newest accepted version, if it is one of those

    def standing(self, d: str | None) -> tuple[dict | None, dict | None]:
        """(how this digest was approved, the signed decision or the record itself).

        The first is {"kind": "test"}, or who approved it and where, or None if the digest is not approved. The second is
        None for a test. For a signed approval it has `statement`, and for a record `record`."""
        proof = self.found.get(d)
        if proof is None or proof["kind"] == "test":
            return proof, None
        if proof["kind"] == "record":
            return proof["project"].summary(proof["record"]), {"record": proof["record"]}
        return signed.summary(proof["statement"]), {k: v for k, v in proof.items() if k != "kind"}

    def explain(self, d: str | None = None) -> list[dict]:
        """The problems. If nothing else says why there is no approval, say that there is no record."""
        if any("because" in p or p["reason"] in records.NO_PROJECT for p in self.problems):
            return self.problems
        if d is not None and d not in self.found and not any(d and d in p.get("record", "") for p in self.problems):
            return self.problems + [{"reason": self.unusable.get(d, "no-record-for-this-version"), "expected": f"{records.FOLDER}/{d}.md"}]
        if not self.found and not self.problems:
            return [{"reason": "no-approval-record", "expected": f"{records.FOLDER}/<digest>.md"}]
        return self.problems

    def notice(self) -> list[dict]:
        """Problems that a reader of the current version must see: a decision that is newer, or whose time is not known."""
        proof = self.found.get(self.current) or {}
        since = decided(proof)["decided_at"] if proof.get("kind") in ("record", "signed") else ""
        return [p for p in self.problems if p["reason"] != "not-signed" and p.get("decided_at", "9") >= since]


def check_usable(snap: dict, proof: dict | None) -> None:
    """Raise StoreError if a conflict is open, or if the document or the row tables are not the approved ones."""
    if snap.get("blocked"):
        # An undisposed conflict means the revision cannot be used, whatever the approval says.
        raise StoreError("snapshot-blocked")
    try:
        check_document(snap)
        if proof:
            check_tables(snap, proof)
    except (KeyError, TypeError, AttributeError):
        raise StoreError("stored-snapshot-not-readable")


def _problem(rec: dict, reason: str) -> dict:
    return {"record": rec["path"], "reason": reason, "decided_at": rec["decided_at"]}


def decided(proof: dict) -> dict:
    """The part of a signed decision or of a record that names the digests."""
    return proof.get("statement") or proof["record"]


def _latest(good: list[dict], unusable: list[dict]) -> tuple[str | None, str | None, list[dict]]:
    """(the newest accepted version, the newest one if it cannot be used, problems). An older version must not pass for
    the current one, so a newer accepted one that cannot be used leaves no current version."""
    ids = {r["ontology_id"] for r in good}
    last = max((r["decided_at"] for r in good), default="")
    newer = [r for r in unusable if not good or (r["ontology_id"] in ids and r["decided_at"] >= last)]
    # An older version that is only missing here is normal after a new clone.
    problems = [_problem(r, r["why"]) for r in unusable if r in newer or r["why"] != "not-sealed-here"]
    if len(ids) > 1:
        return None, None, problems + [{"reason": "several-ontologies", "ontologies": sorted(ids)}]
    if newer:
        return None, max(newer, key=lambda r: r["decided_at"])["snapshot_digest"], problems
    newest = [r["snapshot_digest"] for r in good if r["decided_at"] == last]
    if len(newest) > 1:
        return None, None, problems + [{"reason": "accepted-at-the-same-time", "digests": newest}]
    return (newest[0] if newest else None), None, problems


def _same(old: str, new: str) -> bool:
    """Do two stored snapshots hold the same version?"""
    try:
        a, b = ({k: v for k, v in json.loads(x).items() if k != "scope_source"} for x in (old, new))
    except (ValueError, AttributeError):  # a damaged file
        return False
    return a == b


def check_document(snap: dict) -> None:
    """A person approves the review document, so it must be the one that ONKC writes for these claims."""
    want = [x["sha256"] for x in snap["manifest"]["documents"] if x["path"] == "review/ontology.md"]
    if want != [sha256_hex(render(snap["manifest"]["records"]).encode("utf-8"))]:
        raise StoreError("review-text-mismatch")


def check_tables(snap: dict, st: dict) -> None:
    """The row tables sit beside the digest. The decision names them, so that none can be removed or added."""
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
