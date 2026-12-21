"""Plain RDF terms and a deterministic Turtle writer.

The export profile forbids blank nodes, so a graph is a set of (s, p, o) with
IRI subjects. Sorting the N-Triples lines gives the canonical form (RDFC-1.0
needs no relabeling without blank nodes).
"""
from __future__ import annotations

import re
from typing import NamedTuple

RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
XSD = "http://www.w3.org/2001/XMLSchema#"
OWL = "http://www.w3.org/2002/07/owl#"
SKOS = "http://www.w3.org/2004/02/skos/core#"
SH = "http://www.w3.org/ns/shacl#"
DCT = "http://purl.org/dc/terms/"


class IRI(str):
    __slots__ = ()


class Lit(NamedTuple):
    value: str
    datatype: str | None = None
    lang: str | None = None


def lit(v, datatype: str | None = None, lang: str | None = None) -> Lit:
    if datatype == XSD + "string":
        datatype = None
    return Lit(str(v), datatype, lang)


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r")


def nt(term) -> str:
    if isinstance(term, IRI):
        return f"<{term}>"
    if term.lang:
        return f'"{_esc(term.value)}"@{term.lang}'
    if term.datatype:
        return f'"{_esc(term.value)}"^^<{term.datatype}>'
    return f'"{_esc(term.value)}"'


def canonical(triples) -> str:
    """Sorted N-Triples, one line per distinct triple."""
    return "".join(sorted({f"{nt(s)} {nt(p)} {nt(o)} .\n" for s, p, o in triples}))


_LOCAL = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_-]*$")


def turtle(triples, prefixes: dict[str, str]) -> str:
    """Deterministic Turtle: fixed prefixes, subjects and predicates in sorted order."""
    pref = sorted(prefixes.items(), key=lambda kv: -len(kv[1]))

    def short(t) -> str:
        if isinstance(t, IRI):
            for name, ns in pref:
                if t.startswith(ns) and _LOCAL.match(t[len(ns):]):
                    return f"{name}:{t[len(ns):]}"
            return f"<{t}>"
        if t.lang:
            return f'"{_esc(t.value)}"@{t.lang}'
        if t.datatype:
            return f'"{_esc(t.value)}"^^{short(IRI(t.datatype))}'
        return f'"{_esc(t.value)}"'

    by_s: dict = {}
    for s, p, o in set(triples):
        by_s.setdefault(s, {}).setdefault(p, set()).add(o)
    out = [f"@prefix {n}: <{ns}> ." for n, ns in sorted(prefixes.items())]
    for s in sorted(by_s, key=str):
        preds = []
        for p in sorted(by_s[s], key=lambda x: (x != RDF + "type", nt(x))):
            objs = ", ".join(short(o) for o in sorted(by_s[s][p], key=nt))
            preds.append(f"    {'a' if p == RDF + 'type' else short(p)} {objs}")
        out.append("\n" + short(s) + "\n" + " ;\n".join(preds) + " .")
    return "\n".join(out) + "\n"
