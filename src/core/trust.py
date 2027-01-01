"""The source list: the one committed file in a project that says which sources ONKC may read.

The project is the Git repository that holds the evidence. ONKC takes the list from its current commit, never from
another path, so a caller cannot pass a wider one. Whoever can commit to the project can still change the list. The
report therefore names the commit that did.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from .canon import sha256_hex
from .sources import EvidenceScope
from .stewards import no_duplicates

LIST = "onkc/evidence-scope.json"
# The locked list of the invented example. It works from any path, because it grants only pinned, invented sources.
EXAMPLE_LIST = "eedf7f8f4d4103a77a849c63c70f066f3234b3eb7ae220fa215ce54cdfde1107"
NOTES = {
    "evidence-not-in-a-project": "The evidence folder is not in a Git repository that git can read. Put it in a folder of the "
                                 f"project's repository, and commit the source list there as {LIST}.",
    "git-missing": "ONKC reads the source list from the current commit, and it cannot run git. Install git.",
    "scope-inside-evidence": f"The source list must be outside the evidence. Put the evidence in a folder of the project, beside {LIST}.",
    "scope-not-the-project-list": "ONKC uses only the project's own source list. Leave out --scope.",
    "scope-not-committed": "The source list is missing from the current commit, or the file differs from it. The person who "
                           "decides on source access must check it and commit it.",
    "scope-unreadable": "The committed source list is not valid. It needs scope_id, actor and grants, and each grant needs family, "
                        "source_id, root, relative_path, revision and anchor.",
}


class ScopeError(RuntimeError):
    """No trusted source list, so no source may be opened."""

    def __init__(self, code: str, expected: Path | str = LIST):
        super().__init__(code)
        self.code, self.expected = code, str(expected)

    def report(self) -> dict:
        return {"envelope": "onkc.error/1", "error": self.code, "expected": self.expected,
                "note": "No source was opened. " + NOTES[self.code]}


def inside(path: Path, folder: Path) -> bool:
    """Is path in folder on disk, however it is spelled? Two spellings can name one folder on a case-blind disk."""
    return any(p.exists() and os.path.samefile(p, folder) for p in path.resolve().parents)


def _git(folder: Path, *args: str) -> bytes | None:
    """The output of git, or None if it fails. The caller's GIT_ variables must not choose another repository."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        r = subprocess.run(["git", "--no-replace-objects", "-C", str(folder), *args], env=env, capture_output=True,
                           stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        raise ScopeError("git-missing")
    return r.stdout if r.returncode == 0 else None


def _parse(data: bytes, expected: Path | str) -> EvidenceScope:
    try:
        return EvidenceScope.from_json(json.loads(data, object_pairs_hook=no_duplicates))
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise ScopeError("scope-unreadable", expected)


def load_scope(given: str | None, evidence: Path) -> tuple[EvidenceScope, dict | None]:
    """(source list, where it comes from). Raise ScopeError before any source is opened.

    `given` is the caller's --scope. It can only name the project's list again, or the example's locked list."""
    if given is not None and sha256_hex(data := Path(given).read_bytes()) == EXAMPLE_LIST:
        return _parse(data, given), None
    evidence = evidence.resolve(strict=True)
    top = _git(evidence, "rev-parse", "--show-toplevel")
    if not top:
        raise ScopeError("evidence-not-in-a-project")
    project = Path(os.fsdecode(top.removesuffix(b"\n").removesuffix(b"\r")))
    path = project / LIST
    if given is not None and not (path.exists() and os.path.samefile(given, path)):
        raise ScopeError("scope-not-the-project-list", path)
    if inside(path, evidence):
        raise ScopeError("scope-inside-evidence", path)
    data = _git(project, "cat-file", "blob", f"HEAD:{LIST}")
    if data is None or path.is_symlink() or not path.is_file() or _lines(path.read_bytes()) != _lines(data):
        raise ScopeError("scope-not-committed", path)
    return _parse(data, path), _source(project, data)


def _lines(data: bytes) -> bytes:
    """Git can change the line endings of the working copy."""
    return data.replace(b"\r\n", b"\n")


def _source(project: Path, data: bytes) -> dict:
    last = _git(project, "-c", "log.showSignature=false", "log", "-1", "--format=%H%x00%an%x00%cI", "HEAD", "--", LIST) or b""
    commit, author, date = (last.decode("utf-8", "replace").strip().split("\0") + ["", "", ""])[:3]
    out = {"path": LIST, "sha256": sha256_hex(data), "commit": commit, "author": author, "date": date}
    if (_git(project, "rev-parse", "--is-shallow-repository") or b"").strip() == b"true":
        out["history"] = "shallow"  # the real last change can be older than this clone
    return out
