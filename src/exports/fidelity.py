"""Re-evaluate the small roster from the exported scoped rule descriptions.

Rule facts come from the files, not from the snapshot: ontology.ttl first, and
the rule shape in shapes.ttl when ontology.ttl lost the fact. The result must
match the approved snapshot's own evaluation by the core, and the status set and
grain must be the approved ones, whatever the receipts claim. Both count members
on the last day of the rule's period, so a row that starts later is left out.
"""
from __future__ import annotations

import datetime as _dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.members import count, date_column, row_date  # noqa: E402
from core.period import period, replaced  # noqa: E402
from core.snapshot import value  # noqa: E402

from .mapping import PERIOD_NAMES, Profile, _status_set, period_facts  # noqa: E402
from .receipts import G  # noqa: E402
from .terms import DCT, RDF, SH, XSD, IRI  # noqa: E402


def _members(rows, status_col, key_col, allowed, date_col, as_of) -> list[str] | None:
    if not status_col or not key_col or allowed is None:
        return None
    # A row without a date is not effective.
    return sorted({r.get(key_col) for r in rows if r.get(status_col) in allowed
                   and (date_col is None or (r.get(date_col) and row_date(r[date_col]) <= as_of))})


def _col(field) -> str | None:
    return field.split(".")[-1] if field else None


def exported_rule(onto: G, shapes: G, rule_iri: IRI, prof: Profile) -> dict:
    P = prof.vocab
    shape = IRI(rule_iri + "/shape")

    def one(s, p):
        v = sorted(onto.objs(s, p)) or sorted(shapes.objs(shape, p))
        return v[0] if v else None

    statuses = {o.value for o in onto.objs(rule_iri, P + "allowedStatus")}
    if not statuses:
        for ps in shapes.objs(shape, SH + "property"):
            for pat in shapes.objs(ps, SH + "pattern"):
                statuses |= set(pat.value.removeprefix("^(").removesuffix(")$").split("|"))
    distinct = one(rule_iri, P + "distinctBy")
    status_by = sorted(onto.objs(rule_iri, P + "statusBy"))
    if not status_by:
        status_by = [p for ps in shapes.objs(shape, SH + "property") for p in shapes.objs(ps, SH + "path")]
    status_by = status_by[0] if status_by else None
    field = lambda p: next(iter(onto.objs(p, P + "field")), None) if p else None  # noqa: E731
    f_d, f_s = field(distinct), field(status_by)
    # The date column is the one xsd:date field on the class that the rule applies to.
    dates = sorted({f.value for cls in onto.objs(rule_iri, P + "appliesTo")
                    for ps in shapes.objs(IRI(cls + "/shape"), SH + "property")
                    if IRI(XSD + "date") in shapes.objs(ps, SH + "datatype")
                    for p in shapes.objs(ps, SH + "path") for f in onto.objs(p, P + "field")})
    return {"purpose": getattr(one(rule_iri, P + "purpose"), "value", None),
            "allowed": sorted(statuses) or None, "distinct_by": distinct,
            "distinct_field": f_d.value if f_d else None, "status_field": f_s.value if f_s else None,
            "date_field": dates[0] if len(dates) == 1 else None}


def representations(onto: G, shapes: G, rule_iri: IRI, prof: Profile) -> dict:
    """Every exported representation of a rule's material facts, per file."""
    P = prof.vocab
    shape = IRI(rule_iri + "/shape")
    patterns = [frozenset(pat.value.removeprefix("^(").removesuffix(")$").split("|"))
                for ps in shapes.objs(shape, SH + "property") for pat in shapes.objs(ps, SH + "pattern")]
    out = {}
    for f, g, s in (("ontology.ttl", onto, rule_iri), ("shapes.ttl", shapes, shape)):
        out[f] = {"purpose": {o.value for o in g.objs(s, P + "purpose")},
                  "period": {(n, o) for n in PERIOD_NAMES for o in g.objs(s, P + n)},
                  "distinctBy": set(g.objs(s, P + "distinctBy"))}
    out["ontology.ttl"]["status"] = [frozenset(o.value for o in onto.objs(rule_iri, P + "allowedStatus"))]
    out["ontology.ttl"]["status"] = [x for x in out["ontology.ttl"]["status"] if x]
    out["shapes.ttl"]["status"] = patterns
    return out


def check(manifest: dict, graphs: dict, rows: list[dict] | None, prof: Profile, tables: list[dict] | None = None) -> dict:
    """Return {"ok", "failure", "rules": [...]} for every approved rule.

    Every representation that a file carries must equal the approved value:
    an extra, changed or widened value fails even when another file is right."""
    by = {r["id"]: r for r in manifest["records"]}
    tables = [{"rows": rows}] if rows is not None else tables or []
    onto, shapes = G(graphs["ontology.ttl"]), G(graphs["shapes.ttl"])
    out, failure = [], None
    # Only ontology.ttl carries links between versions, and only the approved ones. A lost link is a material loss.
    links = {(f, s, o) for f, ts in graphs.items() for s, p, o in ts if p == IRI(DCT + "replaces")}
    approved_links = {("ontology.ttl", prof.iri(r["id"]), prof.iri(i)) for r in manifest["records"] for i in replaced(r)}
    if links - approved_links:
        failure = "fail:replaces"
    for rule in sorted((r for r in manifest["records"] if r["kind"] == "rule"), key=lambda r: r["id"]):
        x = prof.iri(rule["id"])
        approved_allowed = sorted(_status_set(rule))
        d_id = value(rule, "distinctBy")["id"]
        approved_d_field = value(by[d_id], "field")["value"]
        approved_s_field = value(by[value(rule, "statusBy")["id"]], "field")["value"]
        when = period(rule, manifest["records"])
        # The last day of the rule. A rule without one is compared on its first day, or not by its members.
        day = when.end or when.start
        as_of = str(day) if day else None
        approved_date = date_column(rule, manifest["records"])
        own = count(rule, manifest["records"], tables, day) if day else {"needs": ["start or end date of the rule"]}
        expect = own.get("members")
        got = exported_rule(onto, shapes, x, prof)
        # Compared on its own, and first: the member lists can agree by luck when no row
        # starts late, and a wrong column may hold no dates at all.
        date_ok = _col(got["date_field"]) == approved_date
        members = None if not date_ok or "needs" in own else _members(own["rows"], _col(got["status_field"]), _col(got["distinct_field"]), got["allowed"],
                           _col(got["date_field"]), day)
        reps = representations(onto, shapes, x, prof)
        want = {"purpose": {value(rule, "purpose")["value"]}, "period": set(period_facts(rule, manifest["records"])), "distinctBy": {prof.iri(d_id)}}
        bad = {"status": False, "grain": False, "purpose": False, "period": False}
        for f, r in reps.items():
            bad["status"] |= any(set(s) != set(approved_allowed) for s in r["status"])
            bad["grain"] |= bool(r["distinctBy"]) and r["distinctBy"] != want["distinctBy"]
            bad["purpose"] |= bool(r["purpose"]) and r["purpose"] != want["purpose"]
            bad["period"] |= bool(r["period"]) and r["period"] != want["period"]
        status_ok = got["allowed"] == approved_allowed and not bad["status"]
        grain_ok = (got["distinct_by"] == prof.iri(d_id) and got["distinct_field"] == approved_d_field
                    and not bad["grain"])
        res = {"rule": rule["id"], "purpose": got["purpose"], "as_of": as_of,
               "date_column": approved_date, "members": members, "expected": expect,
               "status_set": "ok" if status_ok else "changed", "grain": "ok" if grain_ok else "changed",
               "purpose_check": "changed" if bad["purpose"] else "ok",
               "period": "changed" if bad["period"] else "ok",
               "date_field": "ok" if date_ok else "changed"}
        if "needs" in own:  # The files are still checked fact by fact, but there is no list to compare.
            res["members_not_determined"] = own["needs"]
        out.append(res)
        if failure is None:
            if not status_ok:
                failure = "fail:status-set"
            elif not grain_ok:
                failure = "fail:grain"
            elif bad["purpose"]:
                failure = "fail:purpose"
            elif bad["period"]:
                failure = "fail:period"
            elif not date_ok:
                failure = "fail:date-field"
            elif got["status_field"] != approved_s_field:
                failure = "fail:status-field"
            elif members != expect:
                failure = "fail:members"
    return {"ok": failure is None, "failure": failure, "rules": out}
