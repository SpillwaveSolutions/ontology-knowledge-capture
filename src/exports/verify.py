"""Check an export with nothing but the export itself and the steward's public key.

It shows that this steward signed an approval, that the approval is for the sealed content in the export, and that
ontology.md and the Turtle files are what ONKC writes for that content. It cannot see a later withdrawal.
"""
from __future__ import annotations

import json
from pathlib import Path

from core import signed
from core.canon import digest, sha256_hex
from core.snapshot import blocked_subjects
from core.stewards import no_duplicates, public_key
from views.render import render

from .mapping import FILES, Profile, build_graphs, title_of
from .terms import turtle

NOTE = ("The key must come from the steward, not from this export. A withdrawal after the export is not visible here. "
        "In receipts/export.json only the "
        "approval and the digest are checked, so do not rely on its member lists. receipts/*.ttl.json are not checked.")
WRITTEN = {"ontology.md", *FILES, *(f"receipts/{f}.json" for f in FILES), "receipts/export.json", "receipts/decision.json",
           "receipts/sealed.json"}


def verify_export(folder: Path, key_file: Path, prof: Profile) -> dict:
    def out(verdict: str, **more) -> dict:
        return {"envelope": "onkc.export-check/1", "verdict": verdict, **more, "note": NOTE}

    def read(name: str):
        return json.loads((receipts / name).read_text(encoding="utf-8"), object_pairs_hook=no_duplicates)

    receipts = Path(folder) / "receipts"
    if not (receipts / "decision.json").is_file() or not (receipts / "sealed.json").is_file():
        return out("no-signed-decision")
    try:
        key = public_key(Path(key_file).read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError):
        return out("bad-public-key")
    try:
        rec = read("decision.json")
        manifest = read("sealed.json")
        st = rec["statement"]
        st = signed.check(rec, {"stewards": {st["steward"]: {"public_keys": [key], "repositories": [st["repository"]]}},
                                "withdrawn": set(), "second_person": set()})
        if st["decision"] != "approved":
            return out("not-approved")
        if digest(manifest) != st["snapshot_digest"]:
            return out("digest-mismatch")
        if blocked_subjects(manifest["records"]):
            return out("open-conflict")
    except signed.DecisionError as e:
        return out(str(e))
    except (ValueError, TypeError, KeyError, RecursionError):
        return out("malformed-decision")
    # The steward signed this content, so it can be trusted to build the files again.
    doc = render(manifest["records"]).encode("utf-8")
    if [d["sha256"] for d in manifest["documents"]] != [sha256_hex(doc)]:
        return out("review-text-mismatch")
    graphs = build_graphs(manifest, st["snapshot_digest"], title_of({"review/ontology.md": doc}), prof, "approved")
    want = {"ontology.md": doc, **{f: turtle(graphs[f], prof.prefixes()).encode("utf-8") for f in FILES}}
    changed = [f for f, b in want.items() if not (Path(folder) / f).is_file() or (Path(folder) / f).read_bytes() != b]
    try:
        report = read("export.json")
        same = report["approval"] == signed.summary(st) and report["snapshot_digest"] == st["snapshot_digest"]
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        same = False
    changed += [] if same else ["receipts/export.json"]
    if changed:
        return out("changed-file", files=changed)
    found = {p.relative_to(folder).as_posix() for p in (*Path(folder).iterdir(), *receipts.iterdir()) if p.name != ".DS_Store" or p.is_symlink() or not p.is_file()} - {"receipts"}
    if found - WRITTEN:
        return out("unexpected-file", files=sorted(found - WRITTEN))
    return out("ok", approval=signed.summary(st), snapshot_digest=st["snapshot_digest"])
