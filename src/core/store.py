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
  a policy file, or if the log already holds a signed decision. Each of them is enough, so removing one does not turn
  it off.
- In a folder made for tests, the receipts of the test replay count, and every answer says that its approval is a test.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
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

    def _touch(self, project: records.Project | None, lines: list) -> tuple[str | None, dict | None]:
        """(why each version needs a signature, or None; the steward list, or None if it was not needed or this computer
        never had one). Without a reason, a list names the ontologies for which a record is enough. Raises StewardError if the list is lost or cannot be used."""
        if any(r is None or {"envelope", "statement", "signature"} & set(r) for r in lines):
            return "signed-decisions-in-the-log", None
        people = stewards.here()
        if project and project.requires_touch():
            return "approval-policy", None
        if people and not people["record_is_enough"]:
            return "steward-list", None
        return None, people

    def touch_required(self, ontology_id: str) -> str | None:
        """Why this ontology needs a signature here, or None if an accepted record is enough."""
        reason, people = self._touch(self._project()[0], self._lines())
        return reason or ("steward-list" if people and ontology_id not in people["record_is_enough"] else None)

    def _project(self) -> tuple[records.Project | None, list[dict]]:
        try:
            return records.Project(self.project), []
        except records.RecordError as e:
            return None, [{"reason": str(e)}]

    def _approvals(self) -> "Approvals":
        """Every approval that stands, from one reading of the log and of the current commit."""
        lines = self._lines()
        project, lost = self._project()
        try:
            reason, people = self._touch(project, lines)
        except stewards.StewardError as e:
            return Approvals({}, [{"reason": str(e)}])
        policy = [p] if project and project.requires_touch() and (p := records.policy_problem(project)) else []
        found, problems = project.records() if project else ({}, lost)
        if reason:
            signed_ones, why = self._signed(lines)
            extra = [] if signed_ones else [{"reason": "touch-id-required", "because": reason}]
            try:
                stewards.load()
            except stewards.StewardError as e:
                extra += [] if {"reason": str(e)} in why else [{"reason": str(e)}]
            several = {"reason": "several-repositories"} in why
            return Approvals({d: {"kind": "signed", **r} for d, r in signed_ones.items()}, policy + why + extra,
                             None if several or not signed_ones else list(signed_ones)[-1])
        problems = problems + [{"line": n, "reason": "not-signed"} for n, _ in enumerate(lines, 1)]
        good, missing = {}, []
        for d, rec in sorted(found.items(), key=lambda x: (x[1]["decided_at"], x[0])):
            why = None
            if rec["status"] != "accepted":
                why = f"status-{rec['status']}"
            elif people and d in people["withdrawn"]:
                why = "withdrawn"
            elif people and rec["ontology_id"] not in people["record_is_enough"]:
                why = "touch-id-required"
            elif not (self.root / "snapshots" / f"{d}.json").exists():
                missing.append(rec)
                continue
            else:
                try:
                    if self.get(d)["manifest"]["ontology_id"] != rec["ontology_id"]:
                        why = "record-for-another-ontology"
                except StoreError as e:
                    why = str(e).replace(" ", "-")
            if why:
                problems.append({"record": rec["path"], "reason": why})
            else:
                good[d] = {"kind": "record", "project": project, "record": rec}
        current, more = _latest([x["record"] for x in good.values()], missing)
        return Approvals(good, problems + more, current)

    def problems(self, d: str | None = None) -> list[dict]:
        """Why records, or lines of the log, do not count. Always empty in a folder made for tests.

        With `d`, or if there is nothing at all, also say that there is no record."""
        if self.test:
            return []
        a = self._approvals()
        named = [p.get("record", "") for p in a.problems]
        if any("because" in p or p["reason"] in ("state-not-in-a-project", "git-missing") for p in a.problems):
            return a.problems
        if d and d not in a.found and not any(d in n for n in named):
            return a.problems + [{"reason": "no-record-for-this-version", "expected": f"{records.FOLDER}/{d}.md"}]
        if not a.found and not a.problems:
            return [{"reason": "no-approval-record", "expected": f"{records.FOLDER}/<digest>.md"}]
        return a.problems

    def standing(self, d: str) -> tuple[dict | None, dict | None]:
        """(how this digest was approved, the signed decision or the record itself), from one reading.

        The first is {"kind": "test"}, or who approved it and where, or None if the digest is not approved. The second is
        None for a test. For a signed approval it has `statement`, and for a record `record`."""
        if self.test:
            return ({"kind": "test"} if d in self._replayed() else None), None
        return _standing(self._approvals().found.get(d))

    def approval(self, d: str) -> dict | None:
        return self.standing(d)[0]

    def approved(self) -> list[str]:
        """Digests with a standing approval, the oldest approval first."""
        return self._replayed() if self.test else list(self._approvals().found)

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

        None too if it is not clear which one is the latest, for example with approvals for two repositories or ontologies."""
        if not self.test:
            return self._approvals().current
        a = self._replayed()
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
        check_document(snap)
        if rec:
            check_tables(snap, decided(rec))
        return snap, approval


@dataclass
class Approvals:
    found: dict  # {digest: the signed decision or the record}, the oldest first
    problems: list
    current: str | None = None


def decided(proof: dict) -> dict:
    """The part of a signed decision or of a record that names the digests."""
    return proof.get("statement") or proof["record"]


def _standing(proof: dict | None) -> tuple[dict | None, dict | None]:
    if proof is None:
        return None, None
    if proof["kind"] == "record":
        return proof["project"].summary(proof["record"]), {"record": proof["record"]}
    return signed.summary(proof["statement"]), {k: v for k, v in proof.items() if k != "kind"}


def _latest(here: list[dict], missing: list[dict]) -> tuple[str | None, list[dict]]:
    """(the digest of the newest accepted record, why there is none). `missing` are records of versions that are not in this
    state folder: an older version must not pass for the current one."""
    ids = {r["ontology_id"] for r in here}
    if len(ids) > 1:
        return None, [{"reason": "several-ontologies", "ontologies": sorted(ids)}]
    last = max((r["decided_at"] for r in here), default="")
    newer = [r for r in missing if not here or (r["ontology_id"] in ids and r["decided_at"] >= last)]
    if newer:
        return None, [{"record": r["path"], "reason": "not-sealed-here"} for r in newer]
    newest = [r["snapshot_digest"] for r in here if r["decided_at"] == last]
    if len(newest) > 1:
        return None, [{"reason": "accepted-at-the-same-time", "digests": newest}]
    return (newest[0] if newest else None), []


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
