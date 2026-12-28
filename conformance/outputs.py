"""`./scripts/conformance outputs`: ticket C cases E10, E05b and E11, plus the package.

E10  views render from the same snapshot as the text, byte-identical to the
     reviewed fixtures; the pinned mermaid-cli renders every block and the
     node, relation, state and field IDs match the expected view sets; a model
     without a lifecycle emits no lifecycle view; an edited review document
     changes the digest so the approval no longer binds.
E05b an edited candidate (revision B, never approved) exports nothing.
E11  approved A exports twice with identical bytes and receipts; RDFLib and
     Oxigraph parse each file to the locked canonical graph; no blank nodes;
     declarations stay inside the OWL allowlist; SHACL passes the valid focus,
     reports the missing student_id at its path, and a rule shape acts only on
     preselected focus nodes; receipts cover every construct in every file;
     the roster re-evaluates from the exported rules; each locked mutation
     fails with its named code and delivers nothing.
PKG  one version across manifests, reproducible package bytes, verified local
     install, and the installed copy exports the same bytes.

External evidence that cannot run here is reported PENDING, never as a pass:
the Mermaid renderer when $ONKC_MMDC is unset, and the Protégé offline open of
declarations.ttl (evidence/protege/<declarations sha256>.json, recorded on a
workstation). Exit 0 = all pass, 1 = a failure, 3 = only pending items.
`--pending-ok` exits 0 when nothing failed (CI); a release run must not use it.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from core.pipeline import load_json, seal_revision  # noqa: E402
from core.review import ReviewSource, decide  # noqa: E402
from core.sources import EvidenceScope  # noqa: E402
from core.store import Store  # noqa: E402
from exports.export import ExportRefused, export, export_from_store, parse_file  # noqa: E402
from exports.mapping import FILES, load_profile  # noqa: E402
from exports.receipts import inventory  # noqa: E402
from exports.terms import IRI, OWL, RDF, RDFS, SH, Lit, canonical  # noqa: E402
from views.mermaid import RendererMissing, render_svg, renderer  # noqa: E402
from views.render import mermaid_blocks, render, views  # noqa: E402

FIX = ROOT / "fixtures" / "enrollment" / "v1"
CON = ROOT / "contracts" / "rel-001" / "v1"
EXP = FIX / "expected"
REV = {
    "a": (FIX / "manifest.json", FIX / "review"),
    "b": (FIX / "revisions" / "b" / "manifest.json", FIX / "revisions" / "b" / "review"),
    "holdout": (FIX / "holdout" / "manifest.json", FIX / "holdout" / "review"),
}
GRAPH = {"ontology.ttl": "ontology", "declarations.ttl": "declarations", "shapes.ttl": "shapes"}
MARKER = "DENIED-V1-7Q"


class Run:
    def __init__(self):
        self.results = []

    def check(self, case, ok, detail=""):
        self.results.append((case, "pass" if ok else "FAIL", detail))
        return ok

    def pending(self, case, detail):
        self.results.append((case, "PENDING", detail))


def scope():
    return EvidenceScope.from_json(load_json(CON / "evidence-scope.json"))


def sealed(label):
    return seal_revision(*REV[label], FIX, scope())


def prof():
    return load_profile(CON / "profiles.json")


def approved_store(tmp: Path, snaps: dict) -> Store:
    store = Store(tmp / "state", test=True)
    replay, roster = load_json(CON / "review-replay.json"), load_json(CON / "steward-roster.json")
    src = ReviewSource(replay)
    by = {s["digest"]: s for s in snaps.values()}
    for ev in replay["events"]:
        local = by.get(src.prs[ev["pr"]]["digest_by_head"].get(ev["reviewed_head"]))
        rec = decide(ev, src, roster, local["digest"] if local else None)
        if local:
            store.put({k: local[k] for k in ("envelope", "digest", "manifest", "blocked", "rows")})
        store.record(rec)
    return store


# ------------------------------------------------------------------ E10
def e10(run, snaps):
    exp_views = load_json(EXP / "views.json")
    for k, (_, rd) in REV.items():
        doc = render(snaps[k]["manifest"]["records"])
        run.check(f"E10 {k}: rendered review text equals the reviewed bytes",
                  doc.encode() == (rd / "ontology.md").read_bytes())
    v = views(snaps["a"]["manifest"]["records"])
    for name in ("concept", "object", "lifecycle", "schema"):
        run.check(f"E10 {name} view IDs match the expected set", v[name] == exp_views["views"][name])
    nolife = json.loads(json.dumps(snaps["a"]["manifest"]["records"]))
    for r in nolife:
        r["claims"] = [c for c in r["claims"] if c["predicate"] != "transition"]
    doc_nl = render(nolife)
    run.check("E10 a model without lifecycle emits no lifecycle view",
              views(nolife)["lifecycle"] == exp_views["variant_without_lifecycle"]["lifecycle"]
              and "stateDiagram" not in doc_nl and "Lifecycle" not in doc_nl)
    # an edited review document changes the digest, so the approval does not bind
    with tempfile.TemporaryDirectory() as t:
        store = approved_store(Path(t), snaps)
        doc = (REV["a"][1] / "ontology.md").read_bytes()
        edited = seal_revision(*REV["a"], FIX, scope(), documents={"review/ontology.md": doc + b"\nedited\n"})
        run.check("E10 editing the reviewed Markdown invalidates the approval binding",
                  edited["digest"] != snaps["a"]["digest"] and not store.is_approved(edited["digest"])
                  and store.is_approved(snaps["a"]["digest"]))
    # pinned offline renderer
    blocks = mermaid_blocks(render(snaps["a"]["manifest"]["records"]))
    try:
        _, ver = renderer()
    except RendererMissing as e:
        run.pending("E10 Mermaid blocks render with the pinned mermaid-cli", str(e))
        return
    pin = load_json(CON / "lock.json")["tools"]["mermaid_renderer"]["version"]
    if not run.check("E10 mermaid-cli version matches the lock", ver == pin, f"{ver} != {pin}"):
        return
    try:
        svgs = render_svg(blocks)
    except Exception as e:  # noqa: BLE001
        run.check("E10 every Mermaid block renders", False, repr(e)[:300])
        return
    run.check("E10 every Mermaid block renders", len(svgs) == 4 and all("<svg" in s for s in svgs))
    ev = exp_views["views"]
    concept_ids = set(ev["concept"]["nodes"])
    run.check("E10 rendered concept diagram carries every concept node ID",
              all(f"n_{i}" in svgs[0] for i in concept_ids))
    run.check("E10 rendered concept diagram carries its relation labels",
              "registers for" in svgs[0] and svgs[0].count("applies to") >= 2)
    run.check("E10 rendered object diagram carries the example IDs",
              all(f"n_{i}" in svgs[1] for i in ev["object"]["nodes"]))
    run.check("E10 rendered lifecycle diagram carries its states",
              all(s.replace("-", "_") in svgs[2] for life in ev["lifecycle"] for s in life["states"]))
    run.check("E10 rendered ER diagram carries every mapped column",
              all(c in svgs[3] for table in ev["schema"] for c in table["columns"]))


# ------------------------------------------------------------------ E05b / E11
def e05b(run, snaps, tmp):
    store = approved_store(tmp, snaps)
    out = tmp / "out-b"
    try:
        export_from_store(store, out, prof(), snaps["b"]["digest"])
        code = "ok"
    except ExportRefused as e:
        code = e.code
    run.check("E05b edited candidate B is refused", code == "refuse:not-approved", code)
    run.check("E05b no files are delivered for B", not out.exists() or not any(out.iterdir()))
    return store


def e11(run, snaps, store, tmp):
    p = prof()
    o1, o2 = tmp / "x1", tmp / "x2"
    s1 = export_from_store(store, o1, p, snaps["a"]["digest"])
    export_from_store(store, o2, p, snaps["a"]["digest"])
    names = sorted(str(f.relative_to(o1)) for f in o1.rglob("*") if f.is_file())
    run.check("E11 two exports of A have identical artifact and receipt bytes",
              names == sorted(str(f.relative_to(o2)) for f in o2.rglob("*") if f.is_file())
              and all((o1 / n).read_bytes() == (o2 / n).read_bytes() for n in names))
    run.check("E11 bundle has ontology.md, three Turtle files and per-file receipts",
              set(names) == {"ontology.md", *FILES, *(f"receipts/{f}.json" for f in FILES), "receipts/export.json"})
    run.check("E11 exported ontology.md is the reviewed text",
              (o1 / "ontology.md").read_bytes() == (REV["a"][1] / "ontology.md").read_bytes())
    import pyoxigraph
    for f in FILES:
        exp = (EXP / "graphs" / f"{GRAPH[f]}.nq").read_text()
        a = canonical(parse_file(o1 / f))
        st = pyoxigraph.Store()
        st.load(path=str(o1 / f), format=pyoxigraph.RdfFormat.TURTLE)
        b, blank = [], False
        for q in st:
            blank |= any(isinstance(x, pyoxigraph.BlankNode) for x in (q.subject, q.object))
            b.append(f"{q.subject} {q.predicate} {q.object} .\n")
        b = "".join(sorted(set(b)))
        run.check(f"E11 {f}: RDFLib canonical graph equals the locked graph", a == exp)
        run.check(f"E11 {f}: Oxigraph canonical graph equals the locked graph", b == exp)
        run.check(f"E11 {f}: no blank nodes", not blank)
        run.check(f"E11 {f}: no denied marker", MARKER not in (o1 / f).read_text())
    # OWL allowlist
    prof_d = load_json(CON / "profiles.json")["profiles"][0]["files"]["declarations.ttl"]
    allow = {x.replace("owl:", OWL).replace("rdfs:", RDFS) for x in prof_d["allow"]}
    decl = parse_file(o1 / "declarations.ttl")
    used = {pp for _, pp, _ in decl if pp != IRI(RDF + "type")} | {o for _, pp, o in decl if pp == IRI(RDF + "type")}
    rules = {p.iri(r["id"]) for r in snaps["a"]["manifest"]["records"] if r["kind"] == "rule"}
    run.check("E11 declarations.ttl uses only allowlisted OWL terms", used <= allow, sorted(used - allow))
    run.check("E11 declarations.ttl carries no scoped rule and no identity axioms",
              not ({s for s, _, _ in decl} & rules) and IRI(OWL + "sameAs") not in used
              and IRI(OWL + "equivalentClass") not in used)
    shacl(run, o1, snaps, p)
    receipts_and_fidelity(run, o1, snaps, s1, p)
    mutations(run, snaps, p, tmp)
    sha = json.loads((o1 / "receipts" / "export.json").read_text())["files"]["declarations.ttl"]
    ev = ROOT / "evidence" / "protege" / f"{sha}.json"
    if ev.exists():
        e = json.loads(ev.read_text())
        run.check("E11 Protégé offline open shows the expected classes and properties",
                  e.get("declarations_sha256") == sha and e.get("offline") is True
                  and set(e.get("classes", [])) >= {"Student", "Registration"})
    else:
        run.pending("E11 Protégé opens declarations.ttl offline",
                    f"needs workstation evidence at evidence/protege/{sha}.json")


def shacl(run, out, snaps, p):
    import pyshacl
    import rdflib
    lock = load_json(CON / "lock.json")["symbols"]
    reg_cls = rdflib.URIRef(p.iri(lock["REGISTRATION_CLASS"]))
    prop = {k: rdflib.URIRef(p.iri(lock[k])) for k in ("STUDENT_ID", "STATUS", "EFFECTIVE_DATE")}
    rows = snaps["a"]["rows"]["registration-rows"]["rows"]
    XSD = rdflib.XSD

    def data(drop_student=None):
        g = rdflib.Graph()
        for r in rows:
            x = rdflib.URIRef(p.ns + "example/" + r["registration_id"])
            g.add((x, rdflib.RDF.type, reg_cls))
            if r["registration_id"] != drop_student:
                g.add((x, prop["STUDENT_ID"], rdflib.Literal(r["student_id"])))
            g.add((x, prop["STATUS"], rdflib.Literal(r["status"])))
            g.add((x, prop["EFFECTIVE_DATE"], rdflib.Literal(r["effective_date"], datatype=XSD.date)))
        return g

    shapes = rdflib.Graph().parse(out / "shapes.ttl", format="turtle")
    ok, _, _ = pyshacl.validate(data(), shacl_graph=shapes)
    run.check("E11 SHACL: valid registrations conform (rule shapes stay inactive untargeted)", ok)
    ok, rg, _ = pyshacl.validate(data("R001"), shacl_graph=shapes)
    paths = {str(o) for o in rg.objects(None, rdflib.URIRef(SH + "resultPath"))}
    foci = {str(o) for o in rg.objects(None, rdflib.URIRef(SH + "focusNode"))}
    run.check("E11 SHACL: missing student_id is reported at its path on the invalid focus",
              not ok and paths == {str(prop["STUDENT_ID"])} and foci == {p.ns + "example/R001"})
    census = rdflib.URIRef(p.iri(lock["CENSUS"]) + "/shape")
    adv = rdflib.URIRef(p.iri(lock["ADVISING"]) + "/shape")
    ex = lambda i: rdflib.URIRef(p.ns + "example/" + i)  # noqa: E731

    def focus(shape, node):
        # Preselect a focus node the standard way: a copy of the shapes with sh:targetNode on the rule shape.
        g2 = rdflib.Graph()
        for t in shapes:
            g2.add(t)
        g2.add((shape, rdflib.URIRef(SH + "targetNode"), ex(node)))
        return pyshacl.validate(data(), shacl_graph=g2)[0]

    ok_in, ok_out, ok_adv = focus(census, "R001"), focus(census, "R003"), focus(adv, "R003")
    run.check("E11 SHACL: a rule shape acts only on preselected focus nodes, with its own status set",
              ok_in and not ok_out and ok_adv)


def receipts_and_fidelity(run, out, snaps, summary, p):
    inv = inventory(snaps["a"]["manifest"])
    exp_inv = load_json(EXP / "constructs.json")["constructs"]
    key = lambda xs: sorted((x["construct"], x["material"]) for x in xs)  # noqa: E731
    run.check("E11 the source construct inventory equals the locked inventory", key(inv) == key(exp_inv))
    recs = {f: json.loads((out / "receipts" / f"{f}.json").read_text()) for f in FILES}
    for f, r in recs.items():
        run.check(f"E11 {f} receipt lists every construct once",
                  sorted(x["construct"] for x in r["constructs"]) == sorted(x["construct"] for x in inv))
        run.check(f"E11 {f} receipt digest matches the file",
                  r["artifact_sha256"] == summary["files"][f] and r["source"]["snapshot_digest"] == snaps["a"]["digest"])
    by = {f: {x["construct"]: x for x in r["constructs"]} for f, r in recs.items()}
    lock = load_json(CON / "lock.json")["symbols"]
    field = f"{lock['STUDENT_ID']}:field"
    run.check("E11 a per-file loss stays visible when another file carries it",
              by["ontology.ttl"][field]["outcome"] == "preserved" and by["shapes.ttl"][field]["outcome"] == "lost"
              and by["declarations.ttl"][field]["outcome"] == "lost")
    for x in inv:
        if x["material"] and x["construct"].split(":")[1] in ("allowedStatus", "distinctBy"):
            run.check(f"E11 {x['construct']} preserved in ontology.ttl",
                      by["ontology.ttl"][x["construct"]]["outcome"] == "preserved")
    fid = load_json(EXP / "fidelity.json")
    rules = {r["rule"]: r["members"] for r in summary["fidelity"]["rules"]}
    run.check("E11 census re-evaluates to the expected members from the export",
              rules.get(fid["census"]["rule"]) == fid["census"]["members"])
    run.check("E11 advising re-evaluates to the expected members from the export",
              rules.get(fid["advising"]["rule"]) == fid["advising"]["members"])


def mutations(run, snaps, p, tmp):
    lock = load_json(CON / "lock.json")["symbols"]
    C, A, P = lock["CENSUS"], lock["ADVISING"], p.vocab

    def on(rid):
        return lambda s: s in (p.iri(rid), IRI(p.iri(rid) + "/shape"))

    def drop(pred):
        return lambda g: {f: [t for t in ts if not pred(t)] for f, ts in g.items()}

    def leave(g):
        out = {}
        for f, ts in g.items():
            n = []
            for s, pp, o in ts:
                if on(A)(s) and pp == IRI(P + "allowedStatus") and o.value == "on-leave":
                    continue
                if s.startswith(p.iri(A) + "/shape/") and pp == IRI(SH + "pattern"):
                    o = Lit("^(registered)$")
                n.append((s, pp, o))
            out[f] = n
        return out

    def count_regs(g):
        new = IRI(p.ns + "mutant/registration_id")
        out = {f: [(s, pp, new if on(C)(s) and pp == IRI(P + "distinctBy") else o) for s, pp, o in ts]
               for f, ts in g.items()}
        out["ontology.ttl"].append((new, IRI(P + "field"), Lit("registration.registration_id")))
        return out

    muts = {"drop-on-leave-status": leave,
            "drop-distinct-grain": drop(lambda t: on(C)(t[0]) and t[1] == IRI(P + "distinctBy")),
            "count-registrations": count_regs,
            "drop-approval": drop(lambda t: t[1] in (IRI(P + "approvalStatus"), IRI(P + "approvedDigest"))),
            "drop-purpose": drop(lambda t: on(A)(t[0]) and t[1] == IRI(P + "purpose"))}
    def sub(files, pred, new):
        return lambda g: {f: [(s, q, new(o)) if f in files and pred(s, q, o) else (s, q, o) for s, q, o in ts]
                          for f, ts in g.items()}

    isA = lambda s: s.startswith(p.iri(A))  # noqa: E731
    xd = "http://www.w3.org/2001/XMLSchema#date"
    # Changed values, not only dropped ones (ticket D review): each must still block delivery.
    extra = [
        ("period changed in shapes.ttl only", "fail:period",
         sub(("shapes.ttl",), lambda s, q, o: isA(s) and q == P + "validTo", lambda o: Lit("2099-12-31", xd))),
        ("period changed in every file", "refuse:period",
         sub(("ontology.ttl", "shapes.ttl"), lambda s, q, o: isA(s) and q == P + "validTo",
             lambda o: Lit("2099-12-31", xd))),
        ("purpose changed in ontology.ttl only", "fail:purpose",
         sub(("ontology.ttl",), lambda s, q, o: isA(s) and q == P + "purpose", lambda o: Lit("annual-census"))),
        ("shape status pattern widened", "fail:status-set",
         sub(("shapes.ttl",), lambda s, q, o: isA(s) and q == SH + "pattern",
             lambda o: Lit("^(registered|on-leave|withdrawn)$"))),
    ]
    for name, want, mut in extra:
        out = tmp / ("mut-" + name.replace(" ", "-"))
        try:
            export(snaps["a"], True, out, p, mutate=mut)
            code = "ok"
        except ExportRefused as e:
            code = e.code
        run.check(f"E11 mutation {name} -> {want}", code == want and (not out.exists() or not any(out.iterdir())),
                  code)
    for m in load_json(EXP / "fidelity.json")["mutations"]:
        out = tmp / f"mut-{m['id']}"
        try:
            export(snaps["a"], True, out, p, mutate=muts[m["id"]])
            code = "ok"
        except ExportRefused as e:
            code = e.code
        run.check(f"E11 mutation {m['id']} -> {m['expect']}", code == m["expect"], code)
        run.check(f"E11 mutation {m['id']} delivers nothing", not out.exists() or not any(out.iterdir()))


# ------------------------------------------------------------------ package
def package(run, snaps, store, tmp):
    sys.path.insert(0, str(ROOT / "pack"))
    import build
    import install
    vs = build.host_versions()
    v = build.version()
    run.check("PKG one version across plugin.json and the three host manifests",
              all(x == v for x in vs.values()), vs)
    t1, t2 = build.build(tmp / "d1"), build.build(tmp / "d2")
    run.check("PKG package bytes are reproducible", t1.read_bytes() == t2.read_bytes())
    root = install.install(t1, tmp / "inst")
    man = json.loads((root / "PACKAGE-MANIFEST.json").read_text())
    run.check("PKG manifest names one core and three hosts",
              man["core"] == "src/" and man["hosts"] == ["claude-code", "codex", "grok-build"]
              and all((root / h).exists() for h in (".claude-plugin/plugin.json", ".codex-plugin/plugin.json",
                                                    ".grok-plugin/marketplace.json")))
    out = tmp / "inst-out"
    r = subprocess.run([sys.executable, "-I", str(root / "scripts" / "onkc"), "export", "--state",
                        str(store.root), "--out", str(out), "--digest", snaps["a"]["digest"]],
                       capture_output=True, text=True, cwd=tmp)
    ref = tmp / "x1"
    same = r.returncode == 0 and all((out / f).read_bytes() == (ref / f).read_bytes()
                                     for f in ("ontology.md", *FILES))
    run.check("PKG the installed package exports the same bytes", same, r.stderr[-300:])


def main(argv=None) -> int:
    argv = argv or []
    run = Run()
    tmp = Path(tempfile.mkdtemp(prefix="onkc-outputs-"))
    try:
        snaps = {k: sealed(k) for k in REV}
        steps = [lambda: e10(run, snaps)]
        store = None
        try:
            store = e05b(run, snaps, tmp)
            e11(run, snaps, store, tmp)
            package(run, snaps, store, tmp)
        except Exception as exc:  # noqa: BLE001
            run.check("outputs raised", False, repr(exc)[:400])
        for s in steps:
            try:
                s()
            except Exception as exc:  # noqa: BLE001
                run.check("E10 raised", False, repr(exc)[:400])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    failed = [r for r in run.results if r[1] == "FAIL"]
    pending = [r for r in run.results if r[1] == "PENDING"]
    for case, st, detail in run.results:
        print(f"{st.lower() if st == 'pass' else st}  {case}" + (f"  [{detail}]" if st != "pass" and detail else ""))
    passed = len(run.results) - len(failed) - len(pending)
    state = "FAIL" if failed else ("ok, with pending evidence" if pending else "ok")
    print(f"outputs: {state} ({passed}/{len(run.results)} checks, {len(pending)} pending)")
    if failed:
        return 1
    if pending and "--pending-ok" not in argv:
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
