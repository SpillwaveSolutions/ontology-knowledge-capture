"""prepare: copy what an agent may see to a new folder, before the agent starts.

The incoming folder can hold refused sources, and its manifest repeats the claims drafted from them. The new folder has
only the granted sources and their claims. It names a refused source by its entry ID, the reason and an opaque reference.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from .ingest import NoEvidence, read_entry, refused_before
from .pipeline import load_json
from .sources import ANCHOR_RE, EvidenceScope, Refusal, SourceReader, section
from .trust import inside, load_scope

NOTES = {
    "output-exists": "This path already exists, and prepare never replaces or adds to a folder. Choose a new path.",
    "output-inside-evidence": "The new folder must be outside the incoming folder.",
    "incoming-in-the-project": "The incoming folder or its manifest is in the same project as the new folder, where an agent would find it. "
                               "Move it out of the project, to a place that the agent cannot read.",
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
    if inside(out, incoming):
        raise PrepareError("output-inside-evidence", out=str(out))
    scope, source = load_scope(given, out, new=True)
    if source and any(inside(p, Path(source["project"])) for p in (incoming / "x", manifest_path)):
        raise PrepareError("incoming-in-the-project", project=source["project"])
    manifest, files, refusals = select(load_json(manifest_path), incoming, scope)
    if not manifest["entries"]:
        raise NoEvidence(refusals)
    _write(out, files | {"manifest.json": (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode()})
    return {"envelope": "onkc.prepared/1", "out": str(out), "manifest": str(out / "manifest.json"), "files": sorted(files),
            "refusals": refusals, "other_sections": other_sections(manifest["entries"], files)} | ({"scope_source": source} if source else {})


def select(given: dict, incoming: Path, scope: EvidenceScope) -> tuple[dict, dict[str, bytes], list[dict]]:
    """(the new manifest, its files, every refusal). The files are the bytes that were checked, not a second read."""
    kept, left, files, refusals = [], [], {}, refused_before(given)
    reader = SourceReader()
    for e in given["entries"]:
        try:
            text, _ = read_entry(e, incoming, scope, reader)
            if os.path.isabs(_name(e)) or Path(_name(e)).parts[0].casefold() in ("..", "manifest.json"):
                raise Refusal("path-escape", e)  # it has no place in the new folder
        except Refusal as r:
            refusals.append(r.record())
            left.append(e)
            continue
        files[_name(e)] = text.encode("utf-8")
        kept.append({k: e[k] for k in ENTRY} | {"assertions": [{k: a[k] for k in ASSERTION} for a in e["assertions"]]})
    shared = [e["entry_id"] for e in left if not scope.allows(e) and _shares(e, kept)]
    if shared:
        raise PrepareError("refused-section-in-a-granted-file", entries=sorted(shared))
    hidden = _ids(left) - _ids(kept)  # only a refused source mentions these records
    refusals.sort(key=lambda r: (r["entry_id"] or "", r["reason"]))
    return ({"schema_version": 2} | {k: given[k] for k in TOP if k in given}
            | {"subjects": [{k: s[k] for k in SUBJECT if k in s} for s in given["subjects"] if s["id"] not in hidden],
               "entries": kept, "refused": refusals}), files, refusals


def _name(e: dict) -> str:
    """The path of the file in the pack."""
    return os.path.normpath(os.path.join(e["root"], e["relative_path"]))


def _shares(e: dict, kept: list[dict]) -> bool:
    """Is this refused section in a file that is copied? One that is granted in that file under another ID is not hidden by leaving it out."""
    same = [k for k in kept if _name(k).casefold() == _name(e).casefold() or k["revision"] == e["revision"]]
    return bool(same) and e["anchor"] not in {k["anchor"] for k in same}


def _ids(entries: list[dict]) -> set[str]:
    out = set()
    for a in (a for e in entries for a in e["assertions"]):
        obj = a["object"] if isinstance(a["object"], dict) else {}
        out |= {a["subject"], *(obj[k] for k in ("id", "via") if isinstance(obj.get(k), str))}
    return out


def other_sections(entries: list[dict], files: dict[str, bytes]) -> dict[str, list[str]]:
    """Per copied file, the anchored sections that have no grant. The agent can read them, because files are copied whole."""
    out = {}
    for name, data in files.items():
        text, anchors = data.decode("utf-8"), {e["anchor"] for e in entries if _name(e) == name}
        granted = {m.group(2) for a in anchors for m in map(ANCHOR_RE.match, section(text, a).splitlines()) if m} | anchors
        if more := [m.group(2) for m in map(ANCHOR_RE.match, text.splitlines()) if m and m.group(2) not in granted]:
            out[name] = more
    return out


def _write(out: Path, files: dict[str, bytes]) -> None:
    """Write beside the new folder and rename at the end, so that a folder with this name is always complete."""
    out.parent.mkdir(parents=True, exist_ok=True)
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
