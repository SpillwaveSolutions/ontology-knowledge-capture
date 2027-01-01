"""prepare: copy what an agent may see to a new folder, before the agent starts.

The incoming folder can hold refused sources, and its manifest repeats the claims drafted from them. The new folder has
only the granted sources and their claims. It names a refused source by its entry ID, the reason and an opaque reference.
"""
from __future__ import annotations

import json
import os
import shutil
import unicodedata
from pathlib import Path

from .ingest import NoEvidence, read_entry, refused_before
from .pipeline import load_json
from .sources import ANCHOR_RE, EvidenceScope, Refusal, SourceReader, section
from .trust import ScopeError, inside, load_scope

NOTES = {
    "output-exists": "This path already exists, and prepare never replaces or adds to a folder. Choose a new path.",
    "output-parent-missing": "The folder that should hold the new folder does not exist. Make it first, or choose another path.",
    "output-not-in-a-project": "The new folder is not in a Git repository that works and that belongs to you. Choose a path for --out in the project that "
                               "holds the source list. Leave the incoming folder where it is.",
    "names-too-similar": "Two granted files have different content, and many disks take their names for the same one. Rename one, then pin and grant it again.",
    "output-inside-evidence": "The new folder must be outside the incoming folder.",
    "incoming-in-the-project": "The incoming folder or its manifest is in the same project as the new folder, or is reached through a link there. "
                               "Keep it out of the project, in a place that the agent cannot read.",
    "refused-section-in-a-granted-file": "A granted file also holds a section that is refused. A grant covers the hash of the whole file, so ONKC cannot "
                                         "cut the section out. Put it in a file of its own, then pin and grant the changed file again.",
}
# Any other field is left out, because nothing checks what it says.
TOP = ("fixture_id", "revision_label", "ontology_id")
ENTRY = ("entry_id", "family", "source_id", "root", "relative_path", "revision", "sha256", "anchor", "kind", "requested_scope")
ASSERTION = ("subject", "predicate", "object", "basis")
SUBJECT = ("id", "type", "kind")


class PrepareError(RuntimeError):
    def __init__(self, code: str, **detail):
        super().__init__(code)
        self.code, self.detail = code, detail

    def report(self) -> dict:
        return {"envelope": "onkc.error/1", "error": self.code, **self.detail, "note": "Nothing was written. " + NOTES[self.code]}


def prepare(manifest_path: Path, incoming: Path, out: Path, given: str | None) -> dict:
    incoming.resolve(strict=True)
    if out.exists() or out.is_symlink():
        raise PrepareError("output-exists", out=str(out))
    if not out.parent.is_dir():
        raise PrepareError("output-parent-missing", out=str(out))
    if inside(out, incoming):
        raise PrepareError("output-inside-evidence", out=str(out))
    try:
        scope, source = load_scope(given, out, new=True)
    except ScopeError as e:
        if e.code == "evidence-not-in-a-project":
            raise PrepareError("output-not-in-a-project", out=str(out))  # the usual note would move the evidence to the agent
        raise
    if source and any(_reached_in(p, Path(source["project"])) for p in (incoming / "x", manifest_path)):
        raise PrepareError("incoming-in-the-project", project=source["project"])
    manifest, files, more = select(load_json(manifest_path), incoming, scope)
    if not manifest["entries"]:
        raise NoEvidence(manifest["refused"])
    _write(out, files | {"manifest.json": (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode()})
    return {"envelope": "onkc.prepared/1", "out": str(out), "manifest": str(out / "manifest.json"), "files": sorted(files),
            "refusals": manifest["refused"], "other_sections": more} | ({"scope_source": source} if source else {})


def _reached_in(path: Path, folder: Path) -> bool:
    """Is path in folder on disk, or is it reached through a link there?"""
    return inside(path, folder) or any(p.exists() and os.path.samefile(p, folder) for p in Path(os.path.abspath(path)).parents)


def select(given: dict, incoming: Path, scope: EvidenceScope) -> tuple[dict, dict[str, bytes], dict[str, list[str]]]:
    """(the new manifest, its files, per file the sections without a grant). The files are the bytes that were checked, not a second read."""
    kept, left, files, refusals = [], [], {}, refused_before(given)
    reader = SourceReader()
    for e in given["entries"]:
        try:
            text, _ = read_entry(e, incoming, scope, reader)
            # The new folder has no place for these.
            if Path(e["root"]).is_absolute() or ".." in Path(e["root"]).parts or Path(_name(e)).parts[0].casefold() == "manifest.json":
                raise Refusal("path-escape", e)
        except Refusal as r:
            refusals.append(r.record())
            left.append(e)
            continue
        files[_name(e)] = text.encode("utf-8")
        kept.append({k: e[k] for k in ENTRY} | {"assertions": [{k: a[k] for k in ASSERTION} for a in e["assertions"]]})
    _check_names(files)
    shared = [str(e.get("entry_id")) for e in left if not scope.allows(e) and _shares(e, kept, incoming)]
    if shared:
        raise PrepareError("refused-section-in-a-granted-file", entries=sorted(shared))
    named = _ids(kept)  # another record can come from a refused source
    manifest = {"schema_version": 2} | {k: given[k] for k in TOP if k in given} | {
        "subjects": [{k: s[k] for k in SUBJECT if k in s} for s in given["subjects"] if s["id"] in named],
        "entries": kept, "refused": sorted(refusals, key=lambda r: (r["entry_id"] or "", r["reason"]))}
    return manifest, files, _other_sections([e for e in given["entries"] if scope.allows(e)], files)


def _name(e: dict) -> str:
    """The path of the file in the pack."""
    return os.path.normpath(os.path.join(e["root"], e["relative_path"]))


def _check_names(files: dict[str, bytes]) -> None:
    """Many disks take note.md and Note.md for one file, so one would replace the other."""
    seen: dict[str, str] = {}
    for name in files:
        other = seen.setdefault(unicodedata.normalize("NFC", name).casefold(), name)
        if files[other] != files[name]:
            raise PrepareError("names-too-similar", files=sorted([other, name]))


def _shares(e: dict, kept: list[dict], incoming: Path) -> bool:
    """Is this refused section in a file that is copied? One that is granted in that file under another ID is not hidden by leaving it out."""
    try:
        path = incoming / e["root"] / e["relative_path"]
    except (KeyError, TypeError):
        path = incoming / "no path"  # the revision can still match
    same = [k for k in kept if k["revision"] == e.get("revision") or path.exists() and os.path.samefile(path, incoming / _name(k))]
    return bool(same) and e.get("anchor") not in {k["anchor"] for k in same}


def _ids(entries: list[dict]) -> set[str]:
    out = set()
    for a in (a for e in entries for a in e["assertions"]):
        obj = a["object"] if isinstance(a["object"], dict) else {}
        out |= {a["subject"], *(obj[k] for k in ("id", "via") if isinstance(obj.get(k), str))}
    return out


def _other_sections(granted: list[dict], files: dict[str, bytes]) -> dict[str, list[str]]:
    """Per copied file, the anchored sections that have no grant. The agent can read them, because files are copied whole."""
    out = {}
    for name, data in files.items():
        text, known = data.decode("utf-8"), {e["anchor"] for e in granted if _name(e) == name}
        for a in tuple(known):
            known |= {m.group(2) for m in map(ANCHOR_RE.match, (section(text, a) or "").splitlines()) if m}
        if more := [m.group(2) for m in map(ANCHOR_RE.match, text.splitlines()) if m and m.group(2) not in known]:
            out[name] = more
    return out


def _write(out: Path, files: dict[str, bytes]) -> None:
    """Write beside the new folder and rename at the end, so that a folder with this name is always complete."""
    part = out.with_name(f".{out.name}.part-{os.getpid()}")
    part.mkdir()
    try:
        for name, data in files.items():
            (part / name).parent.mkdir(parents=True, exist_ok=True)
            (part / name).write_bytes(data)
        part.rename(out)
    except BaseException:
        shutil.rmtree(part, ignore_errors=True)
        raise
