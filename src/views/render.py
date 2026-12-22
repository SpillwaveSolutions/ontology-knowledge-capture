"""Render the review Markdown and its Mermaid views from one set of records.

Every diagram node is `n_<ULID>` of an ontology record, so a reader can match a
box to its record. A view with nothing to show is left out: no empty lifecycle.
The same records give the same bytes every time.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.snapshot import value, values  # noqa: E402


# The REL-001 test data says that it is invented. Its IDs share this prefix, which
# covers about one second of ULID time. A copy of the test data keeps the sentence.
FIXTURE_IDS = "01MAAYBR"
FIXTURE_NOTE = "Synthetic ONKC REL-001 fixture. Every identity, date and record here is invented test data."


def title(records: list[dict]) -> str:
    """The ontology's name, from the scope of its claims: `library-pilot` gives "Library ontology"."""
    scopes = sorted({c["scope"] for r in records for c in r["claims"] if c.get("scope")})
    name = " and ".join(" ".join(s.removesuffix("-pilot").replace("-", " ").split()) for s in scopes)
    return f"{name[0].upper()}{name[1:]} ontology" if name else "Ontology"


def _label(rec) -> str:
    v = value(rec, "label")
    return v["value"] if v else rec["id"]


def _n(i: str) -> str:
    return "n_" + i


def views(records: list[dict]) -> dict:
    """Structured view model: what each diagram shows, by ID."""
    by = {r["id"]: r for r in records}
    classes = [r for r in records if r["kind"] == "class"]
    rules = [r for r in records if r["type"] == "BusinessRule"]
    objprops = [r for r in records if r["kind"] == "object"]
    concept_edges = []
    for p in objprops:
        d, rg = value(p, "domain"), value(p, "range")
        if d and rg:
            concept_edges.append([d["id"], p["id"], rg["id"]])
    for r in rules:
        a = value(r, "appliesTo")
        if a:
            concept_edges.append([r["id"], "appliesTo", a["id"]])
    obj_nodes, obj_edges = set(), []
    for r in records:
        if r["kind"] != "individual":
            continue
        for rel in values(r, "relatesTo"):
            obj_edges.append([r["id"], rel["via"], rel["id"]])
            obj_nodes |= {r["id"], rel["id"]}
    life = None
    for c in classes:
        ts = values(c, "transition")
        if ts:
            tr = sorted([t["value"]["from"], t["value"]["to"], t["value"]["event"]] for t in ts)
            life = {"subject": c["id"], "states": sorted({x for t in tr for x in t[:2]}), "transitions": tr}
            break
    fields = [r for r in records if r["kind"] == "datatype" and value(r, "field")]
    schema = None
    if fields:
        table = value(fields[0], "field")["value"].split(".")[0]
        schema = {"table": table, "fields": sorted(f["id"] for f in fields),
                  "columns": sorted(value(f, "field")["value"].split(".")[1] for f in fields)}
    return {
        "concept": {"nodes": sorted([c["id"] for c in classes] + [r["id"] for r in rules]),
                    "edges": sorted(concept_edges)},
        "object": {"nodes": sorted(obj_nodes), "edges": sorted(obj_edges)} if obj_edges else None,
        "lifecycle": life,
        "schema": schema,
        "_by": by,
    }


def render(records: list[dict]) -> str:
    v = views(records)
    by = v["_by"]
    classes = sorted((r for r in records if r["kind"] == "class"), key=lambda r: r["id"])
    rules = sorted((r for r in records if r["type"] == "BusinessRule"), key=lambda r: r["id"])
    fixture = bool(records) and all(r["id"].startswith(FIXTURE_IDS) for r in records)
    out = [f"# {title(records)} review", "", *([FIXTURE_NOTE, ""] if fixture else []),
           "## Scoped rules", "",
           "| ID | Rule | Purpose | Valid from | Valid to | Allowed status | Distinct by |",
           "|---|---|---|---|---|---|---|"]
    def cell(r, pred, fmt=lambda v: v["value"]):
        # An undisposed conflict shows every candidate value, so a reviewer sees it.
        vs = values(r, pred)
        if len(vs) > 1:
            return "CONFLICT: " + " vs ".join(fmt(v) for v in vs)
        return fmt(vs[0]) if vs else ""

    for r in rules:
        out.append(f"| `{r['id']}` | {_label(r)} | {cell(r, 'purpose')} | "
                   f"{cell(r, 'validFrom')} | {cell(r, 'validTo')} | "
                   f"{cell(r, 'allowedStatus', lambda v: ', '.join(v['value']))} | "
                   f"{cell(r, 'distinctBy', lambda v: _label(by[v['id']]))} |")
    out += ["", "## Conflicts and dispositions", ""]
    disp = []
    for r in records:
        for d in r["dispositions"]:
            disp.append(f"- `{d['conflict_group']}` on `{r['id']}` {d['predicate']}: credited "
                        f"{', '.join(f'`{x}`' for x in d['credited'])}; excluded "
                        f"{', '.join(f'`{x}`' for x in d['excluded'])}. {d['rationale']}")
    disposed = {d["conflict_group"] for r in records for d in r["dispositions"]}
    open_groups = {}
    for r in records:
        for c in r["claims"]:
            g = c.get("conflict_group")
            if g and g not in disposed:
                open_groups.setdefault((g, r["id"], c["predicate"]), []).append(c["id"])
    for (g, rid, pred), ids in sorted(open_groups.items()):
        disp.append(f"- `{g}` on `{rid}` {pred}: UNRESOLVED between "
                    f"{', '.join(f'`{x}`' for x in sorted(ids))}. Needs a steward disposition before approval.")
    out += disp or ["None."]
    out += ["", "## Concept view", "", "```mermaid", "classDiagram"]
    for r in classes + rules:
        out.append(f'    class {_n(r["id"])}["{_label(r)}"]')
    for s, p, o in v["concept"]["edges"]:
        if p == "appliesTo":
            continue
        out.append(f"    {_n(s)} --> {_n(o)} : {_label(by[p])}")
    for s, p, o in v["concept"]["edges"]:
        if p == "appliesTo":
            out.append(f"    {_n(s)} ..> {_n(o)} : applies to")
    out.append("```")
    if v["object"]:
        out += ["", "## Object view", "", "```mermaid", "flowchart LR"]
        for s, p, o in v["object"]["edges"]:
            out.append(f'    {_n(s)}["{_label(by[s])}"] -->|{_label(by[p])}| {_n(o)}["{_label(by[o])}"]')
        out.append("```")
    if v["lifecycle"]:
        out += ["", "## Lifecycle view", "", "```mermaid", "stateDiagram-v2"]
        starts = sorted({t[0] for t in v["lifecycle"]["transitions"]} - {t[1] for t in v["lifecycle"]["transitions"]})
        for s in starts:
            out.append(f"    [*] --> {s.replace('-', '_')}")
        for a, b, ev in v["lifecycle"]["transitions"]:
            out.append(f"    {a.replace('-', '_')} --> {b.replace('-', '_')} : {ev}")
        out.append("```")
    if v["schema"]:
        out += ["", "## Schema view", "", "```mermaid", "erDiagram", f"    {v['schema']['table'].upper()} {{"]
        for fid in v["schema"]["fields"]:
            f = by[fid]
            out.append(f"        {value(f, 'datatype')['value'].split(':')[1]} {value(f, 'field')['value'].split('.')[1]}")
        out += ["    }", "```"]
    out.append("")
    return "\n".join(out)


def mermaid_blocks(doc: str) -> list[str]:
    blocks, cur = [], None
    for line in doc.splitlines():
        if line.strip() == "```mermaid":
            cur = []
        elif line.strip() == "```" and cur is not None:
            blocks.append("\n".join(cur))
            cur = None
        elif cur is not None:
            cur.append(line)
    return blocks
