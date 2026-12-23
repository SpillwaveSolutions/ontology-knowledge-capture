"""Construct inventory, per-file receipts and the material-loss gate.

Receipts are derived by probing the graphs as parsed back from the written
files, never from what the mapper meant to write. A per-file omission gets a
row even when another file carries the meaning.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.snapshot import value  # noqa: E402
from core.period import replaced  # noqa: E402

from .mapping import FILES, PERIOD_NAMES, Profile, period_facts, _status_set, credited_pins, pin_text  # noqa: E402
from .terms import DCT, IRI, OWL, RDF, RDFS, SH, SKOS, Lit  # noqa: E402

RECEIPT_SCHEMA = "onkc.receipt/1"
MAPPING_REVISION = "rel001-export-v1/mapping-2"
# Losing any of these across all three files refuses the transfer, in this order.
REFUSE_ORDER = ("approval", "identity", "purpose", "period", "provenance", "replaces")


def inventory(manifest: dict) -> list[dict]:
    """Every in-scope construct of a revision and whether it is material."""
    recs = sorted(manifest["records"], key=lambda r: r["id"])
    ont = manifest["ontology_id"]
    inv = [{"construct": "ontology:identity", "subject": ont, "what": "ontology IRI and version", "material": True},
           {"construct": "ontology:approval", "subject": ont, "what": "approved digest and approval status",
            "material": True}]

    def add(r, facet, what, material):
        inv.append({"construct": f"{r['id']}:{facet}", "subject": r["id"], "what": what, "material": material})

    for r in recs:
        k = r["kind"]
        if k in ("class", "concept", "object", "datatype", "rule"):
            add(r, "identity", "stable IRI", True)
            add(r, "label", "preferred label", False)
            add(r, "provenance", "authorized source pins", True)
        if k in ("class", "concept"):
            add(r, "definition", "definition", False)
        if k in ("concept", "rule", "object", "datatype"):
            add(r, "approval", "approval status", True)
        if k == "concept":
            add(r, "conceptOf", "link from SKOS concept to its class (distinct IDs)", False)
        if k == "object":
            add(r, "domain-range", "domain and range", False)
        if k == "datatype":
            add(r, "cardinality", "exactly one per instance", False)
            add(r, "datatype", "literal datatype", False)
            add(r, "field", "source field mapping", False)
        if k == "rule":
            add(r, "purpose", "purpose scope", True)
            add(r, "period", "inclusive validity dates", True)
            if replaced(r):
                add(r, "replaces", "rules that this one replaced", True)
            add(r, "allowedStatus", "inclusion status set", True)
            add(r, "distinctBy", "distinct grain", True)
            add(r, "alias", "alias with source", False)
            add(r, "definition", "rule text", False)
        if k == "class" and value(r, "transition") is not None:
            add(r, "lifecycle", "status transitions", False)
        if k == "individual" and value(r, "relatesTo") is not None:
            add(r, "example", "example instance link", False)
    return inv


class G:
    """A parsed graph with the few lookups the probes need."""

    def __init__(self, triples):
        self.t = set(triples)
        self.sp: dict = {}
        self.subjects, self.objects = set(), set()
        for s, p, o in self.t:
            self.sp.setdefault((s, p), set()).add(o)
            self.subjects.add(s)
            self.objects.add(o)

    def objs(self, s, p) -> set:
        return self.sp.get((s, IRI(p)), set())

    def subj(self, p, o) -> list:
        return sorted(s for s, pp, oo in self.t if pp == IRI(p) and oo == o)


def _ok(outcome, target, reason=""):
    return {"outcome": outcome, "target": target, "reason": reason}


def _lost(reason):
    return {"outcome": "lost", "target": None, "reason": reason}


def probe(fname: str, g: G, c: dict, by: dict, digest: str, prof: Profile) -> dict:
    P = prof.vocab
    facet = c["construct"].split(":", 1)[1]
    x = prof.iri(c["subject"])
    rec = by.get(c["subject"])
    onto, decl, shp = fname == "ontology.ttl", fname == "declarations.ttl", fname == "shapes.ttl"
    shape_of = IRI(x + "/shape")

    if c["construct"] == "ontology:identity":
        if decl and IRI(OWL + "Ontology") in g.objs(x, RDF + "type") and any(
                str(v) == f"{x}/v/{digest}" for v in g.objs(x, OWL + "versionIRI")):
            return _ok("preserved", "owl:Ontology + owl:versionIRI")
        if onto and IRI(SKOS + "ConceptScheme") in g.objs(x, RDF + "type") and Lit(digest) in g.objs(
                x, P + "approvedDigest"):
            return _ok("transformed", "skos:ConceptScheme + prof:approvedDigest", "version carried as digest")
        return _lost("file carries no ontology header")
    if c["construct"] == "ontology:approval":
        if Lit(digest) in g.objs(x, P + "approvedDigest") and Lit("approved") in g.objs(x, P + "approvalStatus"):
            return _ok("preserved", "prof:approvedDigest + prof:approvalStatus")
        return _lost("no approved digest and status in this file" if not decl
                     else "OWL declaration allowlist carries no approval")
    if facet == "identity":
        if x in g.subjects:
            return _ok("preserved", str(x))
        if x in g.objects:
            return _ok("transformed", str(x), "referenced, not described")
        if shape_of in g.subjects:
            return _ok("transformed", str(shape_of), "carried by the subject's shape")
        return _lost("subject not in this file's profile")
    if facet == "label":
        for p, name in ((SKOS + "prefLabel", "skos:prefLabel"), (RDFS + "label", "rdfs:label")):
            if g.objs(x, p):
                return _ok("preserved", name)
        if g.objs(shape_of, RDFS + "label"):
            return _ok("transformed", "shape rdfs:label")
        return _lost("no label for this subject in this file")
    if facet == "provenance":
        want = {Lit(pin_text(p)) for p in credited_pins(rec)}
        have = g.objs(x, DCT + "source")
        if want and want <= have:
            return _ok("preserved", "dcterms:source")
        return _lost("credited source pins missing" if have else "file carries no provenance")
    if facet == "definition":
        if g.objs(x, SKOS + "definition"):
            return _ok("preserved", "skos:definition")
        if g.objs(x, RDFS + "comment"):
            return _ok("transformed", "rdfs:comment")
        return _lost("no definition for this subject in this file")
    if facet == "approval":
        if Lit("approved") in g.objs(x, P + "approvalStatus"):
            return _ok("preserved", "prof:approvalStatus")
        return _lost("no approval status for this subject in this file")
    if facet == "conceptOf":
        if g.objs(x, P + "conceptOf"):
            return _ok("preserved", "prof:conceptOf")
        return _lost("concept-to-class link not in this file")
    if facet == "domain-range":
        if any(p == x for _, p, _ in g.t):
            return _ok("transformed", "typed link between SKOS concepts")
        ps = g.subj(SH + "path", x)
        if any(g.objs(s, SH + "class") for s in ps):
            return _ok("transformed", "sh:path + sh:class on the domain shape")
        return _lost("rdfs:domain and rdfs:range are excluded by the OWL allowlist" if decl
                     else "domain and range not in this file")
    ps = g.subj(SH + "path", x)
    if facet == "cardinality":
        if any(g.objs(s, SH + "minCount") and g.objs(s, SH + "maxCount") for s in ps):
            return _ok("transformed", "sh:minCount + sh:maxCount")
        return _lost("cardinality is carried only by shapes")
    if facet == "datatype":
        if any(g.objs(s, SH + "datatype") for s in ps):
            return _ok("transformed", "sh:datatype")
        return _lost("datatype is carried only by shapes")
    if facet == "field":
        if g.objs(x, P + "field"):
            return _ok("preserved", "prof:field")
        return _lost("field mapping is carried only by ontology.ttl")
    if facet in ("purpose", "period", "allowedStatus", "distinctBy"):
        return _rule_probe(facet, g, x, rec, shape_of, prof, list(by.values()))
    if facet == "replaces":
        if g.objs(x, DCT + "replaces") == {prof.iri(i) for i in replaced(rec)}:
            return _ok("preserved", "dcterms:replaces")
        return _lost("rule replacements are carried only by ontology.ttl")
    if facet == "alias":
        if g.objs(x, SKOS + "altLabel"):
            return _ok("preserved", "skos:altLabel")
        return _lost("aliases are carried only by ontology.ttl")
    if facet in ("lifecycle", "example"):
        return _lost(f"{facet} is not in profile {prof.id}")
    return _lost("no probe for this construct")


def _rule_probe(facet, g: G, x, rec, shape_of, prof: Profile, records: list) -> dict:
    P = prof.vocab
    on_rule, on_shape = x in g.subjects, shape_of in g.subjects
    if facet == "purpose":
        want = Lit(value(rec, "purpose")["value"])
        if want in g.objs(x, P + "purpose"):
            return _ok("preserved", "prof:purpose")
        if want in g.objs(shape_of, P + "purpose"):
            return _ok("transformed", "rule shape prof:purpose")
        return _lost("purpose missing" if on_rule or on_shape else "rule not in this file")
    if facet == "period":
        want = {(n, v.value) for n, v in period_facts(rec, records)}
        seen = False
        for s, how in ((x, "preserved"), (shape_of, "transformed")):
            got = {(n, o.value) for n in PERIOD_NAMES for o in g.objs(s, P + n)}
            seen |= bool(got)
            if got == want:
                return _ok(how, " + ".join(f"prof:{n}" for n in PERIOD_NAMES if n in dict(want)))
        if seen:
            return _lost("validity dates differ from the approved rule")
        return _lost("validity dates missing" if on_rule or on_shape else "rule not in this file")
    if facet == "allowedStatus":
        want = set(_status_set(rec))
        got = {o.value for o in g.objs(x, P + "allowedStatus")}
        if got == want:
            return _ok("preserved", "prof:allowedStatus")
        pats = set()
        for ps in g.objs(shape_of, SH + "property"):
            pats |= {o.value for o in g.objs(ps, SH + "pattern")}
        if any(set(p.removeprefix("^(").removesuffix(")$").split("|")) == want for p in pats):
            return _ok("transformed", "sh:pattern on the status path")
        if got or pats:
            return _lost("status set differs from the approved rule")
        return _lost("status set missing" if on_rule or on_shape else "rule not in this file")
    want = prof.iri(value(rec, "distinctBy")["id"])
    if want in g.objs(x, P + "distinctBy"):
        return _ok("preserved", "prof:distinctBy")
    if want in g.objs(shape_of, P + "distinctBy"):
        return _ok("transformed", "rule shape prof:distinctBy")
    return _lost("distinct grain missing or changed" if on_rule or on_shape else "rule not in this file")


def receipts(manifest: dict, digest: str, graphs: dict, artifact_sha: dict, prof: Profile) -> dict:
    """One deterministic receipt per file. `graphs` maps file name to parsed triples."""
    by = {r["id"]: r for r in manifest["records"]}
    inv = inventory(manifest)
    out = {}
    for f in FILES:
        g = G(graphs[f])
        rows = []
        for c in inv:
            rows.append({"construct": c["construct"], "material": c["material"], **probe(f, g, c, by, digest, prof)})
        out[f] = {"schema": RECEIPT_SCHEMA, "file": f,
                  "source": {"ontology_id": manifest["ontology_id"], "snapshot_digest": digest},
                  "profile": {"id": prof.id, "version": prof.version, "namespace": prof.ns,
                              "namespace_status": prof.namespace_status},
                  "mapping_revision": MAPPING_REVISION, "artifact_sha256": artifact_sha[f], "constructs": rows}
    return out


def material_losses(recs: dict) -> list[str]:
    """Material constructs lost in every file."""
    files = list(recs.values())
    out = []
    for i, row in enumerate(files[0]["constructs"]):
        if row["material"] and all(f["constructs"][i]["outcome"] == "lost" for f in files):
            out.append(row["construct"])
    return out


def refusal(losses: list[str]) -> str | None:
    """The refusal code for material losses, or None. Status set and grain go to fidelity."""
    facets = {c.split(":", 1)[1] for c in losses}
    for f in REFUSE_ORDER:
        if f in facets:
            return f"refuse:{f}"
    return None
