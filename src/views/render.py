"""Render the review Markdown and its Mermaid views from one set of records.

Every diagram node is `n_<ULID>` of an ontology record, so a reader can match a
box to its record. A view with nothing to show is left out: no empty lifecycle.
The same records give the same bytes every time.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.canon import jcs  # noqa: E402
from core.ingest import SINGLE_VALUED  # noqa: E402
from core.period import link_claims, period, replaced  # noqa: E402
from core.snapshot import effective_claims, values  # noqa: E402


# The REL-001 test data says that it is invented. Its IDs share this prefix, which
# covers about one second of ULID time. A copy of the test data keeps the sentence.
FIXTURE_IDS = "01MAAYBR"
FIXTURE_NOTE = "Synthetic ONKC REL-001 fixture. Every identity, date and record here is invented test data."


def title(records: list[dict]) -> str:
    """The ontology's name, from the scope of its claims: `library-pilot` gives "Library ontology"."""
    scopes = sorted({c["scope"] for r in records for c in r["claims"] if c.get("scope")})
    name = " and ".join(" ".join(s.removesuffix("-pilot").replace("-", " ").split()) for s in scopes)
    return f"{name[0].upper()}{name[1:]} ontology" if name else "Ontology"


NOT_STATED = "not stated"
# Every predicate a claim can use, with the name that a reviewer reads. The document shows all of them:
# a reviewer must not approve a value that the document leaves out.
NAMES = {
    "definition": "Definition", "alias": "Other name", "conceptOf": "Concept of", "subClassOf": "Kind of",
    "purpose": "Purpose", "replaces": "Replaces", "validFrom": "Valid from", "validTo": "Valid to", "appliesTo": "Applies to",
    "statusBy": "Status column", "allowedStatus": "Allowed status", "distinctBy": "Counted once by",
    "domain": "From", "range": "To", "field": "Column", "datatype": "Type", "minCount": "At least",
    "maxCount": "At most", "subPropertyOf": "Kind of", "transition": "Status change", "instanceOf": "Example of",
    "relatesTo": "Related to", "deprecated": "Deprecated",
}
# Shown as "not stated" when no source gives them, so that a gap is as visible as a value.
EXPECTED = {
    "class": ("definition",), "concept": ("definition", "conceptOf"),
    "rule": ("definition", "purpose", "validFrom", "validTo", "appliesTo", "statusBy", "allowedStatus", "distinctBy"),
    "object": ("domain", "range"), "datatype": ("domain", "field", "datatype"), "individual": ("instanceOf",),
}


def _flat(x) -> str:
    """One line of text: a line break in a value must not end its list item or table row. Invisible characters show."""
    return "".join(_code_point(c) if unicodedata.category(c) == "Cf" else c for c in " ".join(str(x).split()))


def _code_point(c: str) -> str:
    return f"\\u{ord(c):04x}"


def _exact(x) -> str:
    """A value between quotes, with every space and character that a reader could miss written out."""
    s = "".join(c if c.isprintable() else _code_point(c) for c in json.dumps(x, ensure_ascii=False))
    return re.sub("(?<= ) ", _code_point(" ").replace("\\", r"\\"), s)


def _code(x) -> str:
    return _flat(x).replace("`", "'")


def _cell(x: str) -> str:
    return x.replace("|", "\\|")


def _md(x) -> str:
    """Source text in Markdown, as plain text: it must not hide itself, start markup or fake a source mark."""
    x = re.sub(r"([\\`*\[\]~$])", r"\\\1", _flat(x))
    # An underscore inside a name such as student_id is safe. One at the edge of a word can start italics.
    x = re.sub(r"(?<![^\W_])_+|_+(?![^\W_])", lambda m: r"\_" * len(m.group()), x)
    return x.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _word(x: str) -> str:
    """A name that Mermaid accepts for a state, a table or a column."""
    w = re.sub(r"\W+", "_", str(x)).strip("_") or "unnamed"
    return "c_" + w if w[0].isdigit() else w


def _quoted(x: str) -> str:
    """Text in a diagram. Mermaid reads `#59;` as the character with that number."""
    return "".join(c if c.isalnum() or c in " -_.,()/'" else f"#{ord(c)};" for c in _flat(x))


def _unique(names, word=_word) -> dict[str, str]:
    """A different Mermaid name for each different name, also when only the punctuation differs."""
    out: dict = {}
    for n in sorted(set(names)):
        base = w = word(n)
        i = 2
        while w in out.values():
            w, i = f"{base}_{i}", i + 1
        out[n] = w
    return out


def _label(rec) -> str:
    vs = values(rec, "label")
    return " vs ".join(_flat(v["value"]) for v in vs) if vs else rec["id"]


def _n(i: str) -> str:
    return "n_" + i


def _ids(rec, pred) -> list[str]:
    return [v["id"] for v in values(rec, pred)]


def _columns(rec) -> list[tuple[str, str]]:
    """(table, column) of each source column. The table keeps its schema name: `sales.orders.id`."""
    out = []
    for v in values(rec, "field"):
        table, _, column = str(v["value"]).strip().rpartition(".")
        out.append((table or "table not stated", column))
    return out


def views(records: list[dict]) -> dict:
    """Structured view model: what each diagram shows, by ID. An open conflict shows every candidate."""
    by = {r["id"]: r for r in records}
    classes = [r for r in records if r["kind"] == "class"]
    rules = [r for r in records if r["kind"] == "rule"]
    concept_edges = []
    for p in (r for r in records if r["kind"] == "object"):
        concept_edges += [[d, p["id"], g] for d in _ids(p, "domain") for g in _ids(p, "range")]
    for r in rules:
        concept_edges += [[r["id"], "appliesTo", a] for a in _ids(r, "appliesTo")]
        concept_edges += [[r["id"], "replaces", old] for old in replaced(r)]
    obj_nodes, obj_edges = set(), []
    for r in records:
        if r["kind"] != "individual":
            continue
        for rel in values(r, "relatesTo"):
            obj_edges.append([r["id"], rel.get("via", "relatesTo"), rel["id"]])
            obj_nodes |= {r["id"], rel["id"]}
    life = []
    for c in classes:
        tr = sorted([t["value"]["from"], t["value"]["to"], t["value"]["event"]] for t in values(c, "transition"))
        if tr:
            life.append({"subject": c["id"], "states": sorted({x for t in tr for x in t[:2]}), "transitions": tr})
    tables: dict = {}
    for r in records:
        if r["kind"] == "datatype":
            for table, column in _columns(r):
                tables.setdefault(table, []).append((r["id"], column))
    schema = [{"table": t, "fields": sorted({i for i, _ in cols}), "columns": sorted({c for _, c in cols})}
              for t, cols in sorted(tables.items())]
    return {
        "concept": {"nodes": sorted([c["id"] for c in classes] + [r["id"] for r in rules]),
                    "edges": sorted(concept_edges)},
        "object": {"nodes": sorted(obj_nodes), "edges": sorted(obj_edges)} if obj_edges else None,
        "lifecycle": life or None,
        "schema": schema or None,
        "_by": by,
    }


class _Text:
    """Values as a reviewer reads them, each with the number of the source that it comes from."""

    def __init__(self, records: list[dict]):
        self.by = {r["id"]: r for r in records}
        pins = {jcs(c["pin"]): c["pin"] for r in records for c in r["claims"]}
        self.pins = [pins[k] for k in sorted(pins)]
        self.number = {k: i for i, k in enumerate(sorted(pins), 1)}

        # Records that share a name are told apart by ID. A concept normally shares the name of its class, so
        # a reference to a concept always says so.
        seen: dict = {}
        for r in records:
            if r["kind"] != "concept":
                seen.setdefault(_label(r).casefold(), []).append(r["id"])
        self.shared = {i for ids in seen.values() if len(ids) > 1 for i in ids}

    def plain(self, i: str) -> str:
        """A record's name in a diagram."""
        return self.name(i, lambda x: x, "")

    def name(self, i: str, text=_md, tick: str = "`") -> str:
        """A record's name. Only this code can print an ID between backticks: source text has them escaped."""
        if i not in self.by:
            return f"{tick}{i}{tick}"
        note = ["concept"] * (self.by[i]["kind"] == "concept")
        if note or i in self.shared:
            note.append(f"{tick}{i}{tick}")
        return text(_label(self.by[i])) + (f" ({', '.join(note)})" if note else "")

    def obj(self, o: dict) -> str:
        if "id" in o:
            return f"{self.name(o['via'])} {self.name(o['id'])}" if o.get("via") else self.name(o["id"])
        v = o["value"]
        if isinstance(v, dict):
            v = dict(v)
            text = f"{v.pop('from')} to {v.pop('to')}, when {v.pop('event')}" if {"from", "to", "event"} <= set(v) else ""
            rest = f"also `{_code(json.dumps(v, ensure_ascii=False, sort_keys=True))}`" if v else ""
            return " ".join(x for x in (_md(text), rest) if x)
        if isinstance(v, list):
            # Quotes where a comma or a space in one value would read as two values.
            clear = all(isinstance(x, str) and x == _flat(x) and x and not set(x) & set(',"') for x in v)
            return ", ".join(_md(x if clear else _exact(x)) for x in v)
        # Quotes where a space at an edge, or a second one, would not show.
        return _md(_exact(v) if isinstance(v, str) and " ".join(v.split()) != v else v)

    def cite(self, claims: list[dict]) -> str:
        refs = sorted({(self.number[jcs(c["pin"])], c["basis"]) for c in claims})
        return "[" + ", ".join(f"S{n}" + (" inferred" if b == "inferred" else "") for n, b in refs) + "]"

    def value(self, rec: dict, pred: str) -> str:
        """Every value in force with its sources. An open conflict is marked."""
        groups: dict = {}
        for c in effective_claims(rec):
            if c["predicate"] == pred:
                groups.setdefault(jcs(c["object"]), []).append(c)
        parts = [f"{self.obj(cs[0]['object'])} {self.cite(cs)}" for cs in groups.values()]
        if len(parts) > 1 and pred in SINGLE_VALUED:
            return "CONFLICT: " + " vs ".join(parts)
        return "; ".join(parts)

    def end(self, rule: dict, short: bool = False) -> str:
        """The last day of a rule, with where it comes from. A worked-out date never looks like a stated one."""
        p = period(rule, list(self.by.values()))
        if values(rule, "validTo"):
            return self.value(rule, "validTo")
        newer = " and ".join(self.name(i) for i in p.replaced_by)
        if p.end_basis == "worked-out":
            # The date is only as good as the start it is worked out from, and that start can be inferred.
            basis = [c for i in p.replaced_by for c in effective_claims(self.by[i]) if c["predicate"] == "validFrom"]
            return f"{p.end} (worked out{' from an inferred claim' if p.end_inferred else ''})" if short else f"{p.end} (worked out: the day before {newer} starts {self.cite(basis)})"
        if short:
            return "open" if p.end_basis == "open" else NOT_STATED
        if p.end_basis == "open":
            return f"{NOT_STATED}, so in effect until a newer version replaces it"
        return f"{NOT_STATED}: replaced by {newer}, and the sources do not settle when"

    def lines(self, rec: dict, skip: tuple = ()) -> list[str]:
        out = [f"- ID: `{rec['id']}`", f"- Name: {self.value(rec, 'label') or NOT_STATED}"]
        for pred, name in NAMES.items():
            text = self.end(rec) if (rec["kind"], pred) == ("rule", "validTo") else self.value(rec, pred)
            if pred not in skip and (text or pred in EXPECTED.get(rec["kind"], ())):
                out.append(f"- {name}: {text or NOT_STATED}")
            if pred == "replaces" and rec["kind"] == "rule":
                out += [f"- Replaced by: {self.name(i)} {self.cite(link_claims(self.by[i], rec['id']))}" for i in period(rec, list(self.by.values())).replaced_by]
        return out


def _claim_set(rec: dict) -> set:
    return {jcs([c["predicate"], c["object"], c["basis"], c["pin"]]) for c in effective_claims(rec)
            if c["predicate"] != "conceptOf"}


def _terms(records: list[dict], t: _Text) -> list[str]:
    """Classes, and concepts. A concept with no claim that its class lacks is one line there."""
    classes = [r for r in records if r["kind"] == "class"]
    concepts = [r for r in records if r["kind"] == "concept"]
    twin = {}
    for c in concepts:
        of = _ids(c, "conceptOf")
        if len(of) == 1 and of[0] in {r["id"] for r in classes} and _claim_set(c) <= _claim_set(t.by[of[0]]):
            twin.setdefault(of[0], []).append(c)
    merged = {c["id"] for cs in twin.values() for c in cs}
    out = []
    for r in classes + [c for c in concepts if c["id"] not in merged]:
        out += [f"### {_md(_label(r))}" + (" (concept)" if r["kind"] == "concept" else ""), "", *t.lines(r)]
        out += [f"- Concept record, which adds nothing to this: `{c['id']}` {t.cite([x for x in effective_claims(c) if x['predicate'] == 'conceptOf'])}"
                for c in twin.get(r["id"], [])]
        out.append("")
    return out


def _changes(rules: list[dict], t: _Text) -> list[str]:
    """One entry for each rule that replaced another: only what differs, old beside new."""
    out = []
    for new in rules:
        for i in replaced(new):
            old = t.by[i]
            p_old, p_new = period(old, list(t.by.values())), period(new, list(t.by.values()))
            out += [f"### {_md(_label(new))} replaces {_md(_label(old))}", "",
                    f"- Source of the change: {t.cite(link_claims(new, i))}"]
            if p_new.start is None:
                out.append("- When: the sources do not settle when the new version starts. "
                           "`resolve` asks about a date that this leaves open.")
            elif p_old.start and p_new.start <= p_old.start:
                out.append("- Check the dates: the new version does not start after the old one.")
            elif p_old.end and p_old.end >= p_new.start:
                out.append("- Check the dates: the old version does not end before the new one starts, so both apply for a time.")
            rows, same = [["ID", f"`{old['id']}`", f"`{new['id']}`"]], []
            for pred, name in {"label": "Name", **NAMES}.items():
                if pred == "replaces":
                    continue
                a, b = ({jcs(x) for x in values(r, pred)} for r in (old, new))
                if pred == "validTo":
                    rows.append([name, t.end(old), t.end(new)])
                elif a != b:
                    rows.append([name, t.value(old, pred) or NOT_STATED, t.value(new, pred) or NOT_STATED])
                elif a:
                    same.append(name)
            out += ["", *_table(["", "Old version", "New version"], rows), ""]
            if same:
                out += [f"The same in both: {', '.join(same)}.", ""]
    return out


def _conflicts(records: list[dict], t: _Text) -> list[str]:
    out = []
    for r in records:
        disposed = {d["conflict_group"]: d for d in r["dispositions"]}
        groups: dict = {}
        for c in r["claims"]:
            if c.get("conflict_group"):
                groups.setdefault(c["conflict_group"], []).append(c)
        for g, claims in sorted(groups.items()):
            d = disposed.get(g)
            pred = claims[0]["predicate"]
            head = f"- `{g}` on {_md(_label(r))} (`{r['id']}`), {NAMES.get(pred, 'Name')} ({pred}): "
            out.append(head + (_md(d["rationale"]) if d else
                               "UNRESOLVED. Needs a steward disposition before approval."))
            for c in sorted(claims, key=lambda c: c["id"]):
                state = "Candidate" if not d else "Credited" if c["id"] in d["credited"] else "Excluded"
                out.append(f"  - {state} `{c['id']}`: {t.obj(c['object'])} {t.cite([c])}")
    return out or ["None."]


def _table(head: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head),
            *("| " + " | ".join(_cell(x) for x in row) + " |" for row in rows)]


def render(records: list[dict]) -> str:
    records = sorted(records, key=lambda r: r["id"])
    v = views(records)
    by, t = v["_by"], _Text(records)
    kind = lambda k: [r for r in records if r["kind"] == k]  # noqa: E731
    classes, rules = kind("class"), [r for r in records if r["kind"] == "rule"]
    fixture = bool(records) and all(r["id"].startswith(FIXTURE_IDS) for r in records)
    out = [f"# {title(records)} review", "", *([FIXTURE_NOTE, ""] if fixture else []),
           "Each value ends with its source, such as [S1], except in the overview table of rules and in the diagrams. "
           "The list of sources is at the end. \"inferred\" means that "
           "the source does not say it in so many words.", ""]
    terms = _terms(records, t)
    if terms:
        out += ["## Terms", "", *terms]

    def brief(r, pred):
        # An undisposed conflict shows every candidate value, so a reviewer sees it.
        vs = [t.obj(x) for x in values(r, pred)]
        if pred == "validTo" and not vs:
            return t.end(r, short=True)
        p = period(r, records)
        mark = " (inferred)" if (pred == "validFrom" and p.start_inferred) or (pred == "validTo" and p.end_inferred) else ""
        return ("CONFLICT: " if len(vs) > 1 else "") + " vs ".join(vs) + mark if vs else NOT_STATED

    out += ["## Scoped rules", ""]
    if rules:
        preds = ("purpose", "validFrom", "validTo", "allowedStatus", "distinctBy")
        out += _table(["ID", "Rule", "Purpose", "Valid from", "Valid to", "Allowed status", "Distinct by"],
                      [[f"`{r['id']}`", _md(_label(r)), *(brief(r, p) for p in preds)] for r in rules])
        for r in rules:
            out += ["", f"### {_md(_label(r))}", "", *t.lines(r)]
    else:
        out.append("None.")
    if changes := _changes(rules, t):
        out += ["", "## Changed rules", "", "Each entry is one decision: did the new version replace the old one, and is the new version right?", "",
                *changes[:-1]]
    out += ["", "## Conflicts and dispositions", "", *_conflicts(records, t), ""]
    if kind("object"):
        out += ["## Relations", ""]
        for r in kind("object"):
            out += [f"### {_md(_label(r))}", "", *t.lines(r), ""]
    if kind("datatype"):
        shown = ("label", "domain", "field", "datatype", "minCount", "maxCount")
        rows = []
        for r in kind("datatype"):
            more = [f"{name}: {t.value(r, p)}" for p, name in NAMES.items() if p not in shown and t.value(r, p)]
            rows.append([f"`{r['id']}`", *(t.value(r, p) or NOT_STATED for p in shown), "; ".join(more)])
        out += ["## Columns", "", *_table(["ID", "Name", "Belongs to", "Column", "Type", "At least", "At most", "More"],
                                          rows), ""]
    if kind("individual"):
        out += ["## Examples", ""]
        for r in kind("individual"):
            out += [f"### {_md(_label(r))}", "", *t.lines(r), ""]
    out += ["## Concept view", "", "```mermaid", "classDiagram"]
    for r in classes + rules:
        out.append(f'    class {_n(r["id"])}["{_quoted(t.plain(r["id"]))}"]')
    for s, p, o in v["concept"]["edges"]:
        if p not in ("appliesTo", "replaces"):
            out.append(f"    {_n(s)} --> {_n(o)} : {_quoted(_label(by[p]))}")
    for s, p, o in v["concept"]["edges"]:
        if p == "appliesTo":
            out.append(f"    {_n(s)} ..> {_n(o)} : applies to")
        elif p == "replaces":
            out.append(f"    {_n(s)} ..> {_n(o)} : replaces")
    out += ["```", ""]
    if v["object"]:
        node = lambda i: f'{_n(i)}["{_quoted(t.plain(i))}"]'  # noqa: E731
        out += ["## Object view", "", "```mermaid", "flowchart LR"]
        for s, p, o in v["object"]["edges"]:
            out.append(f'    {node(s)} -->|"{_quoted(_label(by[p])) if p in by else "related to"}"| {node(o)}')
        out += ["```", ""]
    if v["lifecycle"]:
        out += ["## Lifecycle view", ""]
        for life in v["lifecycle"]:
            tr = life["transitions"]
            state = _unique(life["states"])
            out += [f"### {_md(_label(by[life['subject']]))}", "", "```mermaid", "stateDiagram-v2"]
            out += [f"    [*] --> {state[s]}" for s in sorted({x[0] for x in tr} - {x[1] for x in tr})]
            out += [f"    {state[a]} --> {state[b]} : {_quoted(ev)}" for a, b, ev in tr]
            out += ["```", ""]
    if v["schema"]:
        out += ["## Schema view", "", "```mermaid", "erDiagram"]
        table_name = _unique([x["table"] for x in v["schema"]], lambda x: _word(x).upper())
        for table in v["schema"]:
            column = _unique(table["columns"])
            out.append(f"    {table_name[table['table']]} {{")
            for fid in table["fields"]:
                types = [_word(str(x["value"]).split(":")[-1]) for x in values(by[fid], "datatype")]
                kind_ = "CONFLICT_" * (len(types) > 1) + "_or_".join(types) or "type_not_stated"
                out += [f"        {kind_} {column[c]}"
                        for tb, c in _columns(by[fid]) if tb == table["table"]]
            out.append("    }")
        out += ["```", ""]
    out += ["## Sources", ""]
    out += [f"- S{i}: `{_code(p['source_id'])}` ({_md(p['family'].upper())}), file `{_code(p['relative_path'])}`, section `{_code(p['anchor'])}`, "
            f"revision `{_code(p['revision'][:12])}`, " + (f"dated {_md(p['date'])} (`{_code(p['date_field'])}`)" if "date" in p else "date not stated") for i, p in enumerate(t.pins, 1)] or ["None."]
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
