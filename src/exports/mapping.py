"""Map an approved snapshot's records to the three rel001-export-v1 graphs.

ontology.ttl carries SKOS concepts, typed links, field mappings, provenance and
scoped rule descriptions. declarations.ttl carries only allowlisted OWL 2
declarations. shapes.ttl carries SHACL Core shapes; rule shapes are untargeted
so a caller must preselect focus nodes. Nothing is a universal class axiom.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.canon import jcs  # noqa: E402
from core.period import period, replaced  # noqa: E402
from core.snapshot import effective_claims, value, values  # noqa: E402

from .terms import DCT, IRI, OWL, RDF, RDFS, SH, SKOS, XSD, lit  # noqa: E402

FILES = ("ontology.ttl", "declarations.ttl", "shapes.ttl")


class Profile:
    def __init__(self, profile: dict):
        self.id = profile["id"]
        self.version = profile["version"]
        self.ns = profile["namespace"]["literal"]
        self.namespace_status = profile["namespace"]["status"]
        self.vocab = self.ns + "profile/" + self.id + "/"
        self.allow = set(profile["files"]["declarations.ttl"]["allow"])

    def p(self, name: str) -> IRI:
        return IRI(self.vocab + name)

    def iri(self, ulid: str) -> IRI:
        return IRI(self.ns + ulid)

    def prefixes(self) -> dict:
        return {"rdf": RDF, "rdfs": RDFS, "xsd": XSD, "owl": OWL, "skos": SKOS, "sh": SH,
                "dcterms": DCT, "onkc": self.ns, "prof": self.vocab}


def load_profile(path: Path, profile_id: str = "rel001-export-v1") -> Profile:
    import json
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return Profile(next(p for p in data["profiles"] if p["id"] == profile_id))


def credited_pins(record: dict) -> list[dict]:
    """Pins of the claims a reviewer kept: the provenance an export may cite."""
    pins = {jcs(c["pin"]): c["pin"] for c in effective_claims(record)}
    return [pins[k] for k in sorted(pins)]


def pin_text(pin: dict) -> str:
    return f"{pin['family']}:{pin['source_id']}@{pin['revision']}#{pin['anchor']}"


def title_of(documents: dict[str, bytes]) -> str:
    """The ontology title is the reviewed document's H1, without its trailing 'review'."""
    first = documents["review/ontology.md"].decode("utf-8").splitlines()[0]
    t = first.lstrip("# ").strip()
    return t[: -len(" review")] if t.endswith(" review") else t


PERIOD_NAMES = ("validFrom", "validTo", "validToWorkedOut", "openEnded", "notStated", "inferred")


def period_facts(rule: dict, records: list[dict]) -> list[tuple]:
    """(name, literal) of each fact about when a rule is in effect. A date that no source states never uses the
    name of a stated one, and `inferred` names each date that no source gives in so many words."""
    p, date = period(rule, records), XSD + "date"
    out = [("validFrom", lit(str(p.start), date)) if p.start else ("notStated", lit("validFrom"))]
    if p.start_inferred:
        out.append(("inferred", lit("validFrom")))
    if p.end:
        name = "validTo" if p.end_basis == "stated" else "validToWorkedOut"
        return out + [(name, lit(str(p.end), date))] + ([("inferred", lit(name))] if p.end_inferred else [])
    return out + ([("openEnded", lit("true", XSD + "boolean"))] if p.end_basis == "open" else [("notStated", lit("validTo"))])


def _v(rec, pred):
    x = value(rec, pred)
    return None if x is None else x.get("value", x.get("id"))


def approval_status(approval: dict | None) -> str:
    """The status that the files carry. A test is never "approved"."""
    return "approved" if approval and approval["kind"] in ("signed", "record") else "test-approved"


def build_graphs(manifest: dict, digest: str, title: str, prof: Profile, status: str = "test-approved") -> dict:
    """manifest is the sealed snapshot manifest (ontology_id plus records). status comes from approval_status."""
    by = {r["id"]: r for r in manifest["records"]}
    ont_id = manifest["ontology_id"]
    P, R = prof.p, prof.iri
    ont = R(ont_id)
    approved = lit(status)
    o, d, s = [], [], []
    kinds = lambda k: sorted((r for r in by.values() if r["kind"] == k), key=lambda r: r["id"])  # noqa: E731

    def sources(rec, out):
        for pin in credited_pins(rec):
            out.append((R(rec["id"]), IRI(DCT + "source"), lit(pin_text(pin))))

    # ontology.ttl
    o += [(ont, IRI(RDF + "type"), IRI(SKOS + "ConceptScheme")),
          (ont, IRI(SKOS + "prefLabel"), lit(title, lang="en")),
          (ont, P("approvedDigest"), lit(digest)),
          (ont, P("approvalStatus"), approved),
          (ont, P("profile"), lit(prof.id))]
    concept_of = {}
    for c in kinds("concept"):
        x = R(c["id"])
        cls = value(c, "conceptOf")["id"]
        concept_of[cls] = c["id"]
        o += [(x, IRI(RDF + "type"), IRI(SKOS + "Concept")),
              (x, IRI(SKOS + "inScheme"), ont),
              (x, IRI(SKOS + "prefLabel"), lit(_v(c, "label"), lang="en")),
              (x, IRI(SKOS + "definition"), lit(_v(c, "definition"), lang="en")),
              (x, P("conceptOf"), R(cls)),
              (x, P("approvalStatus"), approved)]
        sources(c, o)
    for prop in kinds("object"):
        dom, rng = value(prop, "domain"), value(prop, "range")
        if dom and rng and dom["id"] in concept_of and rng["id"] in concept_of:
            o.append((R(concept_of[dom["id"]]), R(prop["id"]), R(concept_of[rng["id"]])))
    for c in kinds("class"):
        sources(c, o)
    for prop in kinds("object") + kinds("datatype"):
        x = R(prop["id"])
        o += [(x, IRI(RDF + "type"), IRI(RDF + "Property")),
              (x, IRI(RDFS + "label"), lit(_v(prop, "label"), lang="en")),
              (x, P("approvalStatus"), approved)]
        if prop["kind"] == "datatype" and value(prop, "field"):
            o.append((x, P("field"), lit(_v(prop, "field"))))
        sources(prop, o)
    rules = kinds("rule")
    for rule in rules:
        x = R(rule["id"])
        o += [(x, IRI(RDF + "type"), P("ScopedRule")),
              (x, IRI(SKOS + "inScheme"), ont),
              (x, IRI(SKOS + "prefLabel"), lit(_v(rule, "label"), lang="en")),
              (x, IRI(SKOS + "definition"), lit(_v(rule, "definition"), lang="en")),
              (x, P("purpose"), lit(_v(rule, "purpose"))),
              *((x, P(n), v) for n, v in period_facts(rule, manifest["records"])),
              *((x, IRI(DCT + "replaces"), R(i)) for i in replaced(rule)),
              (x, P("distinctBy"), R(value(rule, "distinctBy")["id"])),
              (x, P("statusBy"), R(value(rule, "statusBy")["id"])),
              (x, P("appliesTo"), R(value(rule, "appliesTo")["id"])),
              (x, P("approvalStatus"), approved)]
        for a in values(rule, "alias"):
            o.append((x, IRI(SKOS + "altLabel"), lit(a["value"], lang="en")))
        for st in _status_set(rule):
            o.append((x, P("allowedStatus"), lit(st)))
        sources(rule, o)

    # declarations.ttl: allowlisted OWL 2 declarations only
    d += [(ont, IRI(RDF + "type"), IRI(OWL + "Ontology")),
          (ont, IRI(OWL + "versionIRI"), IRI(f"{ont}/v/{digest}")),
          (ont, IRI(RDFS + "label"), lit(title, lang="en"))]
    for c in kinds("class"):
        x = R(c["id"])
        d += [(x, IRI(RDF + "type"), IRI(OWL + "Class")),
              (x, IRI(RDFS + "label"), lit(_v(c, "label"), lang="en")),
              (x, IRI(RDFS + "comment"), lit(_v(c, "definition"), lang="en")),
              (x, IRI(RDFS + "isDefinedBy"), ont)]
    for prop in kinds("object") + kinds("datatype"):
        x = R(prop["id"])
        kind = "ObjectProperty" if prop["kind"] == "object" else "DatatypeProperty"
        d += [(x, IRI(RDF + "type"), IRI(OWL + kind)),
              (x, IRI(RDFS + "label"), lit(_v(prop, "label"), lang="en")),
              (x, IRI(RDFS + "isDefinedBy"), ont)]

    # shapes.ttl
    one = lambda n: lit(n, XSD + "integer")  # noqa: E731
    for c in kinds("class"):
        props = [p for p in kinds("object") + kinds("datatype")
                 if value(p, "domain") and value(p, "domain")["id"] == c["id"]]
        if not props:
            continue
        ns_ = IRI(R(c["id"]) + "/shape")
        s += [(ns_, IRI(RDF + "type"), IRI(SH + "NodeShape")), (ns_, IRI(SH + "targetClass"), R(c["id"]))]
        for p in props:
            ps = IRI(f"{ns_}/{p['id']}")
            s += [(ns_, IRI(SH + "property"), ps), (ps, IRI(RDF + "type"), IRI(SH + "PropertyShape")),
                  (ps, IRI(SH + "path"), R(p["id"]))]
            if p["kind"] == "object":
                s.append((ps, IRI(SH + "class"), R(value(p, "range")["id"])))
                continue
            s.append((ps, IRI(SH + "datatype"), IRI(_v(p, "datatype").replace("xsd:", XSD))))
            for k in ("minCount", "maxCount"):
                if value(p, k) is not None:
                    s.append((ps, IRI(SH + k), one(_v(p, k))))
    for rule in rules:
        rs = IRI(R(rule["id"]) + "/shape")
        st = value(rule, "statusBy")["id"]
        ps = IRI(f"{rs}/{st}")
        s += [(rs, IRI(RDF + "type"), IRI(SH + "NodeShape")),
              (rs, IRI(RDFS + "label"), lit(_v(rule, "label"), lang="en")),
              (rs, P("scopedRule"), R(rule["id"])),
              (rs, P("purpose"), lit(_v(rule, "purpose"))),
              *((rs, P(n), v) for n, v in period_facts(rule, manifest["records"])),
              (rs, P("distinctBy"), R(value(rule, "distinctBy")["id"])),
              (rs, IRI(SH + "property"), ps),
              (ps, IRI(RDF + "type"), IRI(SH + "PropertyShape")),
              (ps, IRI(SH + "path"), R(st)),
              (ps, IRI(SH + "minCount"), one(1)),
              (ps, IRI(SH + "pattern"), lit("^(" + "|".join(map(literal, _status_set(rule))) + ")$"))]
    return {"ontology.ttl": o, "declarations.ttl": d, "shapes.ttl": s}


def literal(status: str) -> str:
    """A status as part of sh:pattern, which is a regular expression. A status is plain text."""
    return re.sub(r"([\\.^$|?*+()\[\]{}])", r"\\\1", status)


def pattern_statuses(pattern: str) -> set[str]:
    """The statuses in a pattern that this module wrote. Another pattern stands for itself, so it equals no status set."""
    parts = re.findall(r"(?:\\.|[^|\\])+", pattern.removeprefix("^(").removesuffix(")$"))
    return {re.sub(r"\\(.)", r"\1", p) for p in parts} if pattern == "^(" + "|".join(parts) + ")$" else {pattern}


def _status_set(rule) -> list[str]:
    out = []
    for v in values(rule, "allowedStatus"):
        vals = v["value"] if isinstance(v["value"], list) else [v["value"]]
        out += [x for x in vals if x not in out]
    return out
