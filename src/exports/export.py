"""Export an approved snapshot to <out>/{ontology.md, *.ttl, receipts/}.

Order: refuse an unapproved snapshot before building anything; build the
graphs; write them to a staging folder; parse them back; derive receipts from
the parsed graphs; refuse material loss or failed fidelity. Only a bundle that
passes moves into <out>. A refusal leaves <out> without deliverable files.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.members import rule_needs  # noqa: E402
from core.signed import tables_digest  # noqa: E402
from core.store import decided  # noqa: E402
from core.snapshot import value  # noqa: E402
from views.render import render  # noqa: E402

from . import fidelity, receipts as rc  # noqa: E402
from .mapping import FILES, Profile, approval_status, build_graphs, title_of  # noqa: E402
from .terms import IRI, Lit, turtle  # noqa: E402


NEEDED = {
    "class": ("label", "definition"), "concept": ("label", "definition", "conceptOf"), "object": ("label",),
    "datatype": ("label", "datatype"), "individual": (),
    "rule": ("label", "definition", "purpose", "appliesTo", "statusBy", "allowedStatus", "distinctBy"),
}


def incomplete(records: list[dict]) -> list[dict]:
    """Records without a value that the files need. A start or end date is not one: the files can say that it is not stated."""
    out = []
    for r in sorted(records, key=lambda r: r["id"]):
        missing = [p for p in NEEDED[r["kind"]] if value(r, p) is None]
        if r["kind"] == "rule":
            missing += [p for p in rule_needs(r, records) if p not in missing]
        if r["kind"] == "object" and value(r, "domain") and value(r, "range") is None:
            missing.append("range")
        if missing:
            out.append({"record": r["id"], "missing": missing})
    return out


class ExportRefused(RuntimeError):
    def __init__(self, code: str, detail=None):
        super().__init__(code)
        self.code, self.detail = code, detail


def parse_file(path: Path) -> set:
    """Parse a Turtle file with RDFLib into plain terms. Blank nodes are refused."""
    import rdflib
    g = rdflib.Graph()
    g.parse(path, format="turtle")
    out = set()

    def t(x):
        if isinstance(x, rdflib.BNode):
            raise ExportRefused("refuse:blank-node")
        if isinstance(x, rdflib.URIRef):
            return IRI(str(x))
        dt = str(x.datatype) if x.datatype else None
        return Lit(str(x), None if dt == "http://www.w3.org/2001/XMLSchema#string" else dt, x.language)

    for s, p, o in g:
        out.add((t(s), t(p), t(o)))
    return out


def assess(manifest: dict, digest: str, graphs: dict, sha: dict, tables: list, prof: Profile, status: str) -> dict:
    recs = rc.receipts(manifest, digest, graphs, sha, prof, status)
    losses = rc.material_losses(recs)
    fid = fidelity.check(manifest, graphs, None, prof, tables=tables)
    verdict = rc.refusal(losses) or fid["failure"] or "ok"
    return {"verdict": verdict, "losses": losses, "fidelity": fid, "receipts": recs}


def _dump(obj) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def export(snap: dict, approved: bool, out: Path, prof: Profile, mutate=None, approval: dict | None = None,
           decision: dict | None = None, record: str | None = None) -> dict:
    """Export one sealed snapshot. `mutate(graphs)` is a test hook applied before writing.

    `approval` says how the version was approved. A signed `decision` goes into the export with the sealed content,
    so that another person can check both with the steward's public key (exports/verify.py). A `record` is the text of the
    accepted record in Git. It goes in the same way, but it does not prove who accepted the version."""
    approval = approval or {"kind": "test"}  # only the store knows a real approval
    status = approval_status(approval)
    if not approved:
        raise ExportRefused("refuse:not-approved")
    if snap.get("blocked"):
        raise ExportRefused("refuse:blocked-conflict", {"blocked": snap["blocked"]})
    m, digest = snap["manifest"], snap["digest"]
    doc = render(m["records"]).encode("utf-8")
    want = next(d["sha256"] for d in m["documents"] if d["path"] == "review/ontology.md")
    if hashlib.sha256(doc).hexdigest() != want:
        raise ExportRefused("refuse:review-text-mismatch")
    tables = list(snap.get("rows", {}).values())
    if gaps := incomplete(m["records"]):
        raise ExportRefused("refuse:incomplete", {"incomplete": gaps})
    graphs = build_graphs(m, digest, title_of({"review/ontology.md": doc}), prof, status)
    if mutate:
        graphs = mutate(graphs)
    with tempfile.TemporaryDirectory(prefix="onkc-export-") as tmp:
        stage = Path(tmp)
        files = {"ontology.md": doc}
        for f in FILES:
            files[f] = turtle(graphs[f], prof.prefixes()).encode("utf-8")
        for f, b in files.items():
            (stage / f).write_bytes(b)
        parsed = {f: parse_file(stage / f) for f in FILES}
        sha = {f: hashlib.sha256(files[f]).hexdigest() for f in FILES}
        result = assess(m, digest, parsed, sha, tables, prof, status)
        if result["verdict"] != "ok":
            raise ExportRefused(result["verdict"], result)
        (stage / "receipts").mkdir()
        for f, r in result["receipts"].items():
            files[f"receipts/{f}.json"] = _dump(r)
        if decision:
            files["receipts/decision.json"], files["receipts/sealed.json"] = _dump(decision), _dump(m)
        if record:
            files["receipts/approval-record.md"], files["receipts/sealed.json"] = record.encode("utf-8"), _dump(m)
        summary = {"schema": "onkc.export/1", "snapshot_digest": digest, "profile": prof.id, "approval": approval,
                   "verdict": "ok", "fidelity": result["fidelity"],
                   "files": {f: hashlib.sha256(b).hexdigest() for f, b in sorted(files.items())}}
        files["receipts/export.json"] = _dump(summary)
        out = Path(out)
        out.mkdir(parents=True, exist_ok=True)
        if any(out.iterdir()):
            raise ExportRefused("refuse:output-not-empty")
        for f, b in files.items():
            (stage / f).parent.mkdir(parents=True, exist_ok=True)
            (stage / f).write_bytes(b)
        for f in files:
            (out / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(stage / f, out / f)
        return summary


# Why an accepted version cannot be used, and the verdict for it. Any other reason is refuse:not-approved.
REFUSED = {"tables-changed": "refuse:tables-changed", "review-text-mismatch": "refuse:review-text-mismatch",
           "snapshot-blocked": "refuse:blocked-conflict"}


def export_from_store(store, out: Path, prof: Profile, digest: str | None = None) -> dict:
    """Export an approved version from the store. An unapproved digest is refused, never replaced."""
    found = store.approvals()
    d = (found.current or found.newest_lost) if digest is None else digest
    if not d:
        raise ExportRefused("refuse:not-approved", {"approval_problems": found.explain(digest)})
    if d in found.unusable:
        raise ExportRefused(REFUSED.get(found.unusable[d], "refuse:not-approved"), {"approval_problems": found.explain(digest)})
    approval, proof = found.standing(d)
    try:
        snap = store.get(d)
    except Exception:
        raise ExportRefused("refuse:unknown-snapshot")
    if approval is None:
        raise ExportRefused("refuse:not-approved", {"approval_problems": found.explain(digest)})
    if proof and tables_digest(snap) != decided(proof)["tables_digest"]:
        raise ExportRefused("refuse:tables-changed")
    record = proof["record"]["text"] if proof and "record" in proof else None
    shared = {k: v for k, v in approval.items() if k != "project"}  # no folder names of this computer
    summary = export(snap, True, out, prof, approval=shared, decision=None if record else proof, record=record)
    notice = found.notice() if digest is None else []
    return summary | {"approval": approval} | ({"approval_problems": notice} if notice else {})
