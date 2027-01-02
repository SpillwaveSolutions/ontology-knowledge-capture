"""Approval records: one committed Markdown file for each decided version.

    onkc/approvals/<snapshot digest>.md

The file says which status the version has, who decided and when. Git keeps each earlier state of it. ONKC reads the
file from the current commit of the project and compares the digests. It does not check who wrote the file: whoever can
commit to the project can approve. A project that needs more requires Touch ID (docs/approvals.md).
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
from pathlib import Path

from . import trust
from .stewards import no_duplicates

FOLDER = "onkc/approvals"
POLICY = "onkc/approval-policy.json"
POLICY_CONTENT = {"schema": "onkc.approval-policy/1", "requires": "touch-id"}
SCHEMA = "onkc.approval-record/1"
TYPE = "Ontology Approval"
STATUSES = ("accepted", "returned", "rejected", "withdrawn")
FIELDS = ("type", "schema", "status", "ontology_id", "snapshot_digest", "tables_digest", "steward", "decided_at")
NO_PROJECT = ("state-not-in-a-project", "project-not-found", "git-missing")
NOT_RECORDS = {"index.md", "log.md", "README.md"}
HEX64_RE = re.compile(r"[0-9a-f]{64}")
TIME = "%Y-%m-%dT%H:%M:%SZ"
CLOCK_SLACK = _dt.timedelta(minutes=5)
MAX_SIZE = 20000


class RecordError(ValueError):
    """The record does not count. The message is the reason code."""


def plain(text) -> bool:
    return isinstance(text, str) and bool(text.strip()) and text.isprintable()


def parse(data: bytes, name: str) -> dict:
    """The fields of a record. Raise RecordError if it is not a clean one. Any status is returned, not only `accepted`."""
    if len(data) > MAX_SIZE:
        raise RecordError("malformed-record")
    try:
        lines = data.decode("utf-8").replace("\r\n", "\n").split("\n")
        if lines[0] != "---":
            raise ValueError("front matter")
        pairs = []
        for x in lines[1:lines.index("---", 1)]:
            key, colon, value = x.partition(":")
            if not colon or not re.fullmatch(r"[a-z_]+", key):
                raise ValueError("line")
            value = value.strip()
            pairs.append((key, json.loads(value) if value.startswith('"') else value))
        rec = no_duplicates(pairs)
        rec = {k: rec[k] for k in FIELDS}
        when = _dt.datetime.strptime(rec["decided_at"], TIME)
        if not all(plain(v) for v in rec.values()) or rec["type"] != TYPE or rec["schema"] != SCHEMA or when.strftime(TIME) != rec["decided_at"]:
            raise ValueError("value")
        if not HEX64_RE.fullmatch(rec["snapshot_digest"]) or not HEX64_RE.fullmatch(rec["tables_digest"]):
            raise ValueError("digest")
    except (ValueError, KeyError, TypeError, RecursionError):
        raise RecordError("malformed-record")
    if name != f"{rec['snapshot_digest']}.md":
        raise RecordError("record-for-another-version")
    if rec["status"] not in STATUSES:
        raise RecordError("unknown-status")
    if when > _dt.datetime.now(_dt.timezone.utc).replace(tzinfo=None) + CLOCK_SLACK:
        raise RecordError("decided-in-the-future")
    return rec


def text(rec: dict) -> str:
    """The file for a record. The part below the fields is for readers, and ONKC does not read it."""
    quoted = {"ontology_id", "steward"}
    head = "\n".join(f"{k}: {json.dumps(rec[k], ensure_ascii=False) if k in quoted else rec[k]}" for k in FIELDS)
    return (f"---\n{head}\n---\n\n# Approval record\n\n"
            "This record is for the exact version that `snapshot_digest` names. Any change to a claim, a source or the review "
            "document makes another version, which needs its own record. To withdraw an acceptance, change the status to "
            "`withdrawn` and commit.\n")


def now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime(TIME)


class Project:
    """The Git repository that holds a folder, at its current commit."""

    def __init__(self, folder: Path):
        """Raise RecordError if the folder is not in a Git repository that works."""
        if not Path(folder).is_dir():
            raise RecordError("project-not-found")  # else a misspelled folder would mean the repository above it
        found = trust.project_of(Path(folder).resolve())
        try:
            if found is None or trust.git(found, "rev-parse", "--git-dir") is None:
                raise RecordError("state-not-in-a-project")
            self.root = found
            self.head = trust.head_of(found)
        except trust.ScopeError as e:  # no git program
            raise RecordError(e.code)

    def records(self) -> tuple[dict[str, dict], list[dict]]:
        """({digest: record with any status}, why other files do not count)."""
        good, problems = {}, []
        listing = (trust.git(self.root, "ls-tree", "-z", self.head, "--", f"{FOLDER}/") or b"") if self.head else b""
        committed = {}
        for entry in listing.decode("utf-8", "replace").split("\0"):
            if entry:
                about, _, path = entry.partition("\t")
                committed[path] = about.split()[0]
        here = self.root / FOLDER
        names = {Path(p).name for p in committed}
        try:
            names |= {p.name for p in here.iterdir()} if here.is_dir() else set()
        except OSError:
            problems.append({"record": FOLDER, "reason": "record-not-readable"})
        for name in sorted(names - NOT_RECORDS):
            path = f"{FOLDER}/{name}"
            try:
                if name.startswith(".") or name.endswith(".tmp"):
                    continue
                data = trust.committed(self.root, self.head, path) if committed.get(path, "").startswith("100") else None
                file = self.root / path
                if (data is None or here.is_symlink() or here.parent.is_symlink() or file.is_symlink() or not file.is_file()
                        or trust.same_lines(file.read_bytes()) != trust.same_lines(data)):
                    raise RecordError("record-not-committed")
                rec = parse(data, name)
                good[rec["snapshot_digest"]] = rec | {"path": path, "text": data.decode("utf-8")}
            except (RecordError, OSError) as e:
                problems.append({"record": path, "reason": str(e) if isinstance(e, RecordError) else "record-not-readable"})
        return good, problems

    def summary(self, rec: dict) -> dict:
        """What an answer or an export says about this approval, with the last commit that changed the record."""
        out = {"kind": "record", **{k: rec[k] for k in ("ontology_id", "steward", "decided_at")}, "record": rec["path"],
               "project": str(self.root)}
        out |= trust.last_change(self.root, self.head, rec["path"]) or {}
        return out | ({"nested": True} if trust.project_of(self.root.parent) else {})

    def write(self, rec: dict) -> Path:
        """Write the record into the folder of the project. It counts after a commit."""
        path = self.root / FOLDER / f"{rec['snapshot_digest']}.md"
        for p in (path, path.parent, path.parent.parent):
            if p.is_symlink() or (p.exists() and p.is_dir() == (p == path)):
                raise RecordError("record-path-not-usable")
        path.parent.mkdir(parents=True, exist_ok=True)
        new = path.with_suffix(f".{os.getpid()}.tmp")
        try:
            with open(new, "x", encoding="utf-8") as f:  # never through a link that is already there
                f.write(text(rec))
            os.replace(new, path)
        except FileExistsError:
            raise RecordError("record-path-not-usable")
        return path


def policies(*folders: Path) -> list[Path]:
    """The repositories that ask for Touch ID: each one above these folders, not only the nearest. A new repository inside
    the project would else hide the policy of the project."""
    found = []
    for folder in folders:
        p = trust.project_of(Path(folder).resolve())
        while p:
            if p not in found and _asks(p):
                found.append(p)
            p = trust.project_of(p.parent) if p != p.parent else None
    return found


def _asks(project: Path) -> bool:
    """Any file at the path of the policy counts, in the commit or in the folder, also a damaged one."""
    if os.path.lexists(project / POLICY):
        return True
    try:
        head = trust.head_of(project)
        return bool(head and trust.git(project, "rev-parse", "--verify", "--quiet", f"{head}:{POLICY}"))
    except trust.ScopeError:  # no git program, so no record counts either
        return False


def policy_problem(project: Path) -> dict | None:
    """A policy file that is damaged still requires Touch ID. Say so."""
    try:
        if json.loads((project / POLICY).read_bytes(), object_pairs_hook=no_duplicates) == POLICY_CONTENT:
            return None
    except (OSError, ValueError, RecursionError):
        pass
    return {"reason": "bad-approval-policy", "file": POLICY}
