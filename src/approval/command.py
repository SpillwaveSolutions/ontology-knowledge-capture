"""onkc approve: read a revision from its pull request, ask the steward, sign, store, and post a copy.

Everything that can be refused is refused before the window opens, so that a touch is never wasted. ONKC reads the
revision on GitHub at one commit and keeps it in memory. The evidence is in the local folder: the revision pins the hash
of each source.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import unicodedata
from pathlib import Path
from urllib.parse import quote

from core import signed, stewards
from core.canon import NumberError
from core.ingest import InvalidClaims, ManifestError, NoEvidence, check_reviewable, ingest
from core.pipeline import JsonError, given_dispositions, parse_json, records_for
from core.snapshot import DispositionError, seal
from core.sources import EvidenceScope
from core.store import Store, StoreError, check_document
from core.trust import load_scope, stored

from . import github, touch, window

STOPPED, NOT_DECIDED = 2, 3


class Stop(RuntimeError):
    def __init__(self, error: str, code: int = STOPPED):
        super().__init__(error)
        self.code = code


# Unicode calls these letters, marks or symbols, but they show nothing
BLANK = re.compile("[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164\ufe00-\ufe0f\uffa0\U000e0100-\U000e01ef]")


def _line(text: str, limit: int = 80) -> str:
    """Text from the pull request on one line, without characters that do not show."""
    text = " ".join("".join(" " if unicodedata.category(c)[0] in "CZ" or BLANK.match(c) else c for c in text).split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _revision(pr: dict, folder: str, scope: EvidenceScope, evidence: Path) -> tuple[dict, dict]:
    """(sealed snapshot, candidates) of the revision at the head of the pull request."""
    def read(name: str) -> bytes:
        return github.file(pr["repository"], f"{folder}/{name}" if folder else name, pr["head"])

    raw = {n: read(n) for n in ("manifest.json", "review/dispositions.json", "review/ontology.md")}
    try:
        manifest, given = (parse_json(raw[n], n) for n in ("manifest.json", "review/dispositions.json"))
        cand = ingest(manifest, evidence, scope)
        check_reviewable(cand)
        records = records_for(cand, given_dispositions(given, "review/dispositions.json"))
        snap = seal(cand, records, scope, {"review/ontology.md": raw["review/ontology.md"]})
    except (InvalidClaims, JsonError, ManifestError, NumberError, NoEvidence, DispositionError):
        raise  # onkc.main explains these
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise Stop("unreadable-revision")
    if snap["blocked"]:
        raise Stop("open-conflict")
    check_document(snap)
    return snap, cand


def _check_setup(a, pr: dict, digest: str) -> None:
    """Would a signature by this steward and key count? The same rules as signed.check, before there is a signature."""
    people = stewards.load()
    signed.check_steward({"steward": a.steward, "repository": pr["repository"], "author": pr["author"]}, people)
    if digest in people["withdrawn"]:
        raise Stop("withdrawn")
    if touch.public(Path(a.key)) not in people["stewards"][a.steward]["public_keys"]:
        raise Stop("key-not-on-the-list")


def _writable(folder: Path) -> bool:
    """Can ONKC write into this folder, or make it?"""
    while not os.path.lexists(folder) and folder != folder.parent:
        folder = folder.parent
    return folder.is_dir() and os.access(folder, os.W_OK | os.X_OK)


def _tables(snap: dict) -> str:
    """The decision covers the row tables too, and the review document does not name one that no claim cites."""
    return ", ".join(sorted(json.dumps(f"{x['pin']['relative_path']}#{x['pin']['anchor']}") for x in snap["rows"].values())) or "none"


def _source_list(source: dict | None) -> list[str]:
    """Where the list of allowed sources comes from. The steward must see an unexpected repository before they decide."""
    if not source:
        return []
    out = [f"Source list: last changed by {_line(source['author'])} in commit {source['commit']}"
           + (" or earlier (this clone is shallow)" if source.get("history") else ""),
           f"Source list project: {json.dumps(source['project'], ensure_ascii=True)}"]
    if outer := source.get("inside_project"):
        out.append(f"WARNING: that project is inside another repository, {json.dumps(outer, ensure_ascii=True)}. Cancel if you did not expect this.")
    return out


def _question(pr: dict, folder: str, snap: dict, cand: dict, steward: str, opened: bool, source: dict | None) -> str:
    settled = len(cand["conflicts"])
    return "\n".join([
        "Do you approve this ontology revision?", "",
        f"Repository: {pr['repository']} ({'private' if pr['private'] else 'PUBLIC'})",
        f"Pull request: {pr['pr']}, opened by {pr['author']}{' (draft)' if pr['draft'] else ''}",
        f"Into branch: {_line(pr['base'])}",
        f"Folder: {json.dumps(folder) if folder else 'the top folder'}",  # in full, and with a code for each unusual character
        f"Commit: {pr['head']}",
        f"Fingerprint: {snap['digest']}",
        f"Ontology ID: {json.dumps(snap['manifest']['ontology_id'])}",  # the review document does not show it
        f"Title: \u201c{_line(pr['title'])}\u201d", "",
        f"{len(cand['claims'])} claims, {settled} conflict{'s' * (settled != 1)} settled, {len(cand['refusals'])} refused.",
        f"Row tables: {_tables(snap)}",
        *_source_list(source),
        f"You sign as {steward}.", "",
        "Read the review document first. " + ("It is open in your browser." if opened else "Open it in the pull request: review/ontology.md in the folder above."),
        "After Approve or Return for changes, your Mac asks for Touch ID."])


def _comment(rec: dict) -> str:
    st = rec["statement"]
    return (f"ONKC: `{st['steward']}` signed the decision **{st['decision']}** for commit `{st['head']}`, "
            f"fingerprint `{st['snapshot_digest']}`.\n\nThis copy is for reference. Only the signature counts, and "
            f"ONKC checks it against its own steward list.\n\n```json\n{json.dumps(rec, indent=1, sort_keys=True)}\n```\n")


OPEN_PROMPT = "If a Touch ID window is still open, click Cancel in it. It has no effect any more."


def approve(a) -> tuple[int, dict]:
    """Returns (exit code, output)."""
    try:
        return 0, _approve(a)
    except (Stop, StoreError, stewards.StewardError, signed.DecisionError, github.GitHubError, touch.BadKey) as e:
        error, code = str(e), getattr(e, "code", STOPPED)
    except touch.TimedOut as e:
        window.tell(f"Nothing was approved, because nobody touched the sensor in time.\n\n{OPEN_PROMPT}")
        return NOT_DECIDED, {"envelope": "onkc.error/1", "error": str(e), "note": f"Nothing was approved. {OPEN_PROMPT}"}
    except touch.NoSignature as e:
        error, code = str(e), NOT_DECIDED
    return code, {"envelope": "onkc.error/1", "error": error, "note": "Nothing was approved. docs/approvals.md explains each error."}


def _approve(a) -> dict:
    folder = a.path.rstrip("/")
    if folder == ".":
        folder = ""
    if folder and any(x in ("", ".", "..") for x in folder.split("/")):
        raise Stop("bad-path")
    if not stewards.REPOSITORY_RE.fullmatch(a.repository) or a.pr < 1:
        raise Stop("bad-pull-request")
    if not window.available():
        raise Stop("no-approve-window")
    if (Path(a.state) / "TEST-STATE").exists():
        raise Stop("test-state")
    if not _writable(Path(a.state).absolute()):
        raise Stop("state-folder-not-writable")
    scope, source = load_scope(a.scope, Path(a.fixture_root))
    pr = github.pull(a.repository, a.pr)
    snap, cand = _revision(pr, folder, scope, Path(a.fixture_root))
    _check_setup(a, pr, snap["digest"])

    document = "/".join(x for x in (folder, "review/ontology.md") if x)
    opened = window.show(f"https://github.com/{pr['repository']}/blob/{pr['head']}/{quote(document)}")
    decision = window.ask(_question(pr, folder, snap, cand, a.steward, opened, source))
    if decision is None:
        raise Stop("canceled", NOT_DECIDED)
    st = signed.statement(
        repository=pr["repository"], pr=pr["pr"], head=pr["head"], author=pr["author"], snapshot_digest=snap["digest"],
        tables_digest=signed.tables_digest(snap), decision=decision, steward=a.steward,
        decided_at=_dt.datetime.now(_dt.timezone.utc).strftime(signed.TIME))
    rec = signed.record(st, touch.sign(signed.statement_bytes(st), Path(a.key)))

    signed.check(rec, stewards.load())
    now = github.pull(a.repository, a.pr)  # read again: a new commit needs a new decision
    if now["head"] != pr["head"]:
        raise Stop("stale-head")
    store = Store(Path(a.state))
    store.put(snap | stored(source))
    store.add_signed(rec, now)
    out = {"envelope": "onkc.approve/1", "decision": decision, "snapshot_digest": snap["digest"], "refusals": cand["refusals"],
           "approval" if decision == "approved" else "signed_decision": signed.summary(st)}
    if source:
        out["scope_source"] = source
    try:
        out["comment"] = github.comment(pr["repository"], pr["pr"], _comment(rec))
    except github.GitHubError as e:
        out["comment_problem"] = str(e)  # the decision counts without the copy
    return out
