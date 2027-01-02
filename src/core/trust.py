"""The source list: the one committed file in a project that says which sources ONKC may read.

The project is the Git repository that holds the evidence. ONKC takes the list from its current commit, never from
another path, so a caller cannot pass a wider one. Whoever can commit to the project can still change the list. The
report therefore names the commit that did.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

from .canon import sha256_hex
from .sources import EvidenceScope
from .stewards import no_duplicates

LIST = "onkc/evidence-scope.json"
# The locked list of the invented example. It works from any path, because it grants only pinned, invented sources.
EXAMPLE_SIZE = 2729
EXAMPLE_LIST = "eedf7f8f4d4103a77a849c63c70f066f3234b3eb7ae220fa215ce54cdfde1107"
NOTES = {
    "evidence-not-in-a-project": "The evidence folder is not in a Git repository that works and that belongs to you. Put it in a folder of the "
                                 f"project's repository, and commit the source list there as {LIST}.",
    "git-missing": "ONKC reads the source list from the current commit, and it cannot run git. Install git.",
    "scope-inside-evidence": f"The source list must be outside the evidence. Put the evidence in a folder of the project, beside {LIST}.",
    "scope-not-the-project-list": "ONKC uses only the project's own source list. Leave out --scope.",
    "scope-not-committed": "The source list is missing from the current commit, the file differs from it, or its content does not fit its Git ID. The person who "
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


def project_of(folder: Path) -> Path | None:
    """The nearest folder above this one, or this folder itself, that is a Git repository.

    ONKC looks for it here and not through git, because a setting in a repository can name another work tree."""
    return next((p for p in (folder, *folder.parents) if (p / ".git").exists()), None)


def git(project: Path, *args: str) -> bytes | None:
    """The output of git for this repository, or None if it fails. Settings of the caller, of the user and of the computer
    do not count: they could name another repository, or stop git in a sandbox that hides the home folder.

    git finds the repository from this folder and no higher, and refuses one that belongs to another user. It may not fetch
    a missing object, because that can start a program that the repository's settings name."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env |= {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_GRAFT_FILE": os.devnull,
            "GIT_CEILING_DIRECTORIES": str(project.parent), "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": "none"}
    try:
        r = subprocess.run(["git", "--no-replace-objects", f"--work-tree={project}", *args], cwd=project, env=env,
                           capture_output=True, stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        raise ScopeError("git-missing")
    return r.stdout if r.returncode == 0 else None


def _text(out: bytes | None) -> str:
    return (out or b"").decode("utf-8", "replace").strip()


def head_of(project: Path) -> str:
    """The current commit, or an empty text before the first one."""
    return _text(git(project, "rev-parse", "--verify", "--quiet", "HEAD^{commit}"))


def committed(project: Path, head: str, path: str = LIST) -> bytes | None:
    """The file in this commit. Its bytes must fit their Git ID, which git does not check when it reads a file."""
    blob = _text(git(project, "rev-parse", "--verify", "--quiet", f"{head}:{path}"))
    data = git(project, "cat-file", "blob", blob) if blob else None
    if data is None or hashlib.new("sha1" if len(blob) == 40 else "sha256", b"blob %d\0" % len(data) + data).hexdigest() != blob:
        return None
    return data


def _parse(data: bytes, expected: Path | str) -> EvidenceScope:
    try:
        return EvidenceScope.from_json(json.loads(data, object_pairs_hook=no_duplicates))
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise ScopeError("scope-unreadable", expected)


def load_scope(given: str | None, evidence: Path, new: bool = False) -> tuple[EvidenceScope, dict | None]:
    """(source list, where it comes from). Raise ScopeError before any source is opened.

    `given` is the caller's --scope. It can only name the project's list again, or the example's locked list.
    `new` says that the evidence folder does not exist yet."""
    if given is not None:
        if evidence.is_dir() and inside(Path(given), evidence):
            raise ScopeError("scope-inside-evidence")  # do not read it: it can be a refused source
        # Read it only if it can be the example's list. Any other file could be a refused source under another name.
        if Path(given).stat().st_size == EXAMPLE_SIZE and sha256_hex(data := Path(given).read_bytes()) == EXAMPLE_LIST:
            return _parse(data, given), None
    evidence = evidence.resolve(strict=not new)
    project = project_of(evidence)
    if project is None or git(project, "rev-parse", "--git-dir") is None:
        raise ScopeError("evidence-not-in-a-project")
    path = project / LIST
    if given is not None and not (path.exists() and os.path.samefile(given, path)):
        raise ScopeError("scope-not-the-project-list", path)
    if not new and inside(path, evidence):
        raise ScopeError("scope-inside-evidence", path)
    head = head_of(project)  # once, so that a commit during the run changes nothing
    data = committed(project, head) if head else None
    if data is None or path.is_symlink() or not path.is_file() or same_lines(path.read_bytes()) != same_lines(data):
        raise ScopeError("scope-not-committed", path)
    return _parse(data, path), _source(project, head, data, path)


def same_lines(data: bytes) -> bytes:
    """Git can change the line endings of the working copy."""
    return data.replace(b"\r\n", b"\n")


def last_change(project: Path, head: str, path: str) -> dict | None:
    """The last commit that changed this file, with its author and date."""
    # rev-list, unlike log, does not read the display settings of the repository.
    last = _text(git(project, "rev-list", "-1", "--encoding=UTF-8", "--format=%H%x00%an%x00%cI", head, "--", path))
    parts = last.partition("\n")[2].split("\0")
    if len(parts) != 3:
        return None
    out = dict(zip(("commit", "author", "date"), parts))
    if _text(git(project, "rev-parse", "--is-shallow-repository")) == "true":
        out["history"] = "shallow"  # the real last change can be older than this clone
    return out


def _source(project: Path, head: str, data: bytes, path: Path) -> dict:
    last = last_change(project, head, LIST)
    if last is None:
        raise ScopeError("scope-not-committed", path)
    out = {"project": str(project), "path": LIST, "sha256": sha256_hex(data), **last}
    if outer := project_of(project.parent):
        out["inside_project"] = str(outer)
    return out


def stored(source: dict | None) -> dict:
    """What a sealed version keeps: no folder names of this computer, only if the project was inside another one."""
    if not source:
        return {}
    kept = {k: v for k, v in source.items() if k not in ("project", "inside_project")}
    return {"scope_source": kept | ({"nested": True} if "inside_project" in source else {})}
