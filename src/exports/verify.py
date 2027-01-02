"""Check an export with nothing but the export itself and, for a signed approval, the steward's public key.

It shows that the approval is for the sealed content in the export, and that ontology.md and the Turtle files are what ONKC
writes for that content. With a key, it also shows that this steward signed the approval. Without one, the approval is a
copy of a record, and anyone could have written it. It cannot see a later withdrawal.
"""
from __future__ import annotations

import json
from pathlib import Path

from core import records, signed
from core.canon import digest, sha256_hex
from core.snapshot import blocked_subjects
from core.stewards import no_duplicates, public_key
from views.render import render

from .mapping import FILES, Profile, build_graphs, title_of
from .terms import turtle

NOTE = ("The key must come from the steward, not from this export. A withdrawal after the export is not visible here. "
        "In receipts/export.json only the "
        "approval and the digest are checked, so do not rely on its member lists. receipts/*.ttl.json are not checked.")
RECORD_NOTE = ("The approval is a copy of a record, and this check cannot tell who wrote it. To see that, look at the record in the Git "
               "history of the project. A withdrawal after the export is not visible here. In receipts/export.json only the steward, the "
               "time and the path of the record, the ontology ID and the digest are checked, and not the commit or its author. The row tables "
               "are not checked either, so do not rely on its member lists. receipts/*.ttl.json are not checked.")
WRITTEN = {"ontology.md", *FILES, *(f"receipts/{f}.json" for f in FILES), "receipts/export.json", "receipts/decision.json",
           "receipts/sealed.json"}
RECORD = "receipts/approval-record.md"


def verify_export(folder: Path, key_file: Path | None, prof: Profile) -> dict:
    def out(verdict: str, **more) -> dict:
        return {"envelope": "onkc.export-check/1", "verdict": verdict, **more, "note": NOTE if key_file else RECORD_NOTE}

    def read(name: str):
        return json.loads((receipts / name).read_text(encoding="utf-8"), object_pairs_hook=no_duplicates)

    receipts = Path(folder) / "receipts"
    if key_file is None:
        return _by_record(Path(folder), prof, out, read)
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
    return _compare(Path(folder), manifest, prof, out, read, lambda said: said == signed.summary(st), WRITTEN, signed.summary(st))


def _by_record(folder: Path, prof: Profile, out, read) -> dict:
    """Check an export whose approval is a record. A signed one needs the key, so it is not checked as a record."""
    if (folder / "receipts/decision.json").exists():
        return out("public-key-needed")
    if not (folder / RECORD).is_file() or not (folder / "receipts/sealed.json").is_file():
        return out("no-approval-record")
    try:
        manifest = read("sealed.json")
        rec = records.parse((folder / RECORD).read_bytes(), f"{digest(manifest)}.md")
        if rec["status"] != "accepted":
            return out("not-approved")
        if rec["ontology_id"] != manifest["ontology_id"]:
            return out("record-for-another-ontology")
        if blocked_subjects(manifest["records"]):
            return out("open-conflict")
        told = {"kind": "record", "ontology_id": rec["ontology_id"], "steward": rec["steward"], "decided_at": rec["decided_at"],
                "record": f"{records.FOLDER}/{rec['snapshot_digest']}.md"}
        return _compare(folder, manifest, prof, out, read, lambda said: {k: said.get(k) for k in told} == told,
                        WRITTEN - {"receipts/decision.json"} | {RECORD}, told)
    except records.RecordError as e:
        return out(str(e))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        return out("malformed-export")


def _compare(folder: Path, manifest: dict, prof: Profile, out, read, same_approval, written: set, approval: dict) -> dict:
    """Write the files again from the sealed content, and compare them with those in the export."""
    d, receipts = digest(manifest), folder / "receipts"
    doc = render(manifest["records"]).encode("utf-8")
    if [d["sha256"] for d in manifest["documents"]] != [sha256_hex(doc)]:
        return out("review-text-mismatch")
    graphs = build_graphs(manifest, d, title_of({"review/ontology.md": doc}), prof, "approved")
    want = {"ontology.md": doc, **{f: turtle(graphs[f], prof.prefixes()).encode("utf-8") for f in FILES}}
    changed = [f for f, b in want.items() if not (Path(folder) / f).is_file() or (Path(folder) / f).read_bytes() != b]
    try:
        report = read("export.json")
        same = same_approval(report["approval"]) and report["snapshot_digest"] == d
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        same = False
    changed += [] if same else ["receipts/export.json"]
    if changed:
        return out("changed-file", files=changed)
    found = {p.relative_to(folder).as_posix() for p in (*Path(folder).iterdir(), *receipts.iterdir()) if p.name != ".DS_Store" or p.is_symlink() or not p.is_file()} - {"receipts"}
    if found - written:
        return out("unexpected-file", files=sorted(found - written))
    return out("ok", approval=approval, snapshot_digest=d)
