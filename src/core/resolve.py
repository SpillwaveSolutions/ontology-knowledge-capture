"""resolve(snapshot, term, purpose, as_of) and compare(expected_ids, observed_ids)."""
from __future__ import annotations

import datetime as _dt
import re

from .period import Period, earlier_versions, later_versions, period
from .snapshot import value, values


def _rules(snapshot: dict) -> list[dict]:
    blocked = set(snapshot.get("blocked", []))
    return [r for r in snapshot["manifest"]["records"]
            if r["kind"] == "rule" and r["id"] not in blocked]


def _names(rule: dict) -> set[str]:
    out = set()
    for p in ("label", "alias"):
        for v in values(rule, p):
            out.add(str(v["value"]).casefold())
    return out


def _date(s: str) -> _dt.date:
    return _dt.date.fromisoformat(s)


class InvalidRowDate(ValueError):
    """A row that counts has a value that is not a date, so no member list is safe."""


def row_date(s: str) -> _dt.date:
    try:
        return _date(s)
    except ValueError:
        raise InvalidRowDate(s) from None


def _by_id(snapshot: dict) -> dict:
    return {r["id"]: r for r in snapshot["manifest"]["records"]}


def _text(rule: dict, predicate: str):
    """A value, or None if no source gives it."""
    v = value(rule, predicate)
    return v["value"] if v else None


def _scope(rule: dict, p: Period) -> dict:
    out = {"rule": rule["id"], "purpose": _text(rule, "purpose")} | p.record()
    if p.stated:
        del out["valid_to_basis"]
    else:
        out["label"] = _text(rule, "label")
    return out


def members_need(rule: dict, by: dict) -> list[str]:
    """What a member list needs and the sources do not say. `by` maps an ID to its record."""
    out = [p for p in ("appliesTo", "allowedStatus", "statusBy", "distinctBy") if value(rule, p) is None]
    out += [f"{p} column" for p in ("statusBy", "distinctBy") if p not in out
            and (value(rule, p)["id"] not in by or value(by[value(rule, p)["id"]], "field") is None)]
    if "appliesTo" in out:
        return out
    # A list counts a row from its date on. If it is not clear which column holds that date, the list would silently
    # count members who start later.
    dates = _columns(rule, by.values(), "xsd:date")
    if len(dates) > 1:
        out.append("which date column counts")
    elif any(value(r, "field") is None for r in dates) or not dates and _columns(rule, by.values(), "xsd:dateTime"):
        out.append("date column")
    used = {(value(rule, p) or {}).get("id") for p in ("statusBy", "distinctBy")}
    # A column with another type, such as `timestamp`, can hold the date that counts.
    if any(r["id"] not in used and _text(r, "datatype") not in KNOWN_TYPES for r in _columns(rule, by.values())):
        out.append("column type")
    return out


KNOWN_TYPES = frozenset("xsd:" + t for t in (
    "date", "dateTime", "string", "normalizedString", "token", "language", "anyURI", "boolean", "decimal", "integer", "int", "long",
    "short", "byte", "nonNegativeInteger", "positiveInteger", "unsignedInt", "unsignedLong", "float", "double", "time", "duration"))


LOOKS_LIKE_A_DATE = re.compile(r"\d{4}-\d\d-\d\d([T ]\d\d:\S*)?|\d{1,2}/\d{1,2}/\d{4}")


def rows_need(rule: dict, by: dict, rows: list[dict]) -> list[str]:
    """What a member list needs and the table does not have. The rule must have all that `members_need` asks for."""
    if not rows:
        return []
    column = {p: _text(by[value(rule, p)["id"]], "field").split(".")[-1] for p in ("statusBy", "distinctBy")}
    dates = _columns(rule, by.values(), "xsd:date")
    if dates:
        column["date"] = _text(dates[0], "field").split(".")[-1]
    out = [f"{p} column in the table" for p, c in column.items() if any(c not in r for r in rows)]
    if out:
        return out
    counted = [r for r in rows if r[column["statusBy"]] in value(rule, "allowedStatus")["value"]]
    out = [f"{p} value in a row that counts" for p in ("distinctBy", "date") if p in column and any(not r[column[p]] for r in counted)]
    # No column is recorded as the date, but one looks like it.
    if not dates and any(LOOKS_LIKE_A_DATE.fullmatch(str(v)) for r in rows for c, v in r.items() if c not in column.values()):
        out.append("date column")
    return out


def _columns(rule: dict, records, datatype: str | None = None) -> list[dict]:
    """The columns of the class that the rule applies to: those with this type, or all of them."""
    target = value(rule, "appliesTo")["id"]
    return [r for r in records if r["kind"] == "datatype" and (value(r, "domain") or {}).get("id") == target
            and datatype in (None, _text(r, "datatype"))]


def _date_column(rule: dict, snapshot: dict) -> str | None:
    """The one xsd:date field on the class the rule applies to, if there is exactly one."""
    cols = [value(r, "field")["value"].split(".")[-1] for r in _columns(rule, snapshot["manifest"]["records"], "xsd:date") if value(r, "field")]
    return cols[0] if len(cols) == 1 else None


def _members(rule: dict, snapshot: dict, rows: list[dict], as_of: _dt.date | None = None) -> list[str]:
    """Distinct members whose status is in the rule's set. When the target class has
    one date field, a row counts only once it is effective on the as-of date: a
    registration that starts later does not exist yet."""
    recs = _by_id(snapshot)
    status_col = value(recs[value(rule, "statusBy")["id"]], "field")["value"].split(".")[-1]
    key_col = value(recs[value(rule, "distinctBy")["id"]], "field")["value"].split(".")[-1]
    allowed = set(value(rule, "allowedStatus")["value"])
    date_col = _date_column(rule, snapshot) if as_of else None

    def live(r):
        return date_col is None or (r.get(date_col) and row_date(r[date_col]) <= as_of)

    return sorted({r[key_col] for r in rows if r.get(status_col) in allowed and live(r)})


def resolve(snapshot: dict | None, term: str, purpose: str | None, as_of: str | None,
            approved: bool, rows: list[dict] | None = None) -> dict:
    base = {"envelope": "onkc.resolution/1", "query": {"term": term, "purpose": purpose, "as_of": as_of}}

    def res(result, reason=None, **kw):
        out = dict(base, result=result)
        if reason:
            out["reason"] = reason
        out.update(kw)
        return out

    if snapshot is None or not approved:
        return res("no_match", "snapshot-not-approved")
    base["snapshot_digest"] = snapshot["digest"]
    named = [r for r in _rules(snapshot) if term.casefold() in _names(r)]
    if not named:
        return res("no_match", "unknown-term")
    records = snapshot["manifest"]["records"]
    periods = {r["id"]: period(r, records) for r in records if r["kind"] == "rule"}

    def in_question(rules):
        return [r for r in rules if periods[r["id"]].on(day) != "out"]

    def scopes(rules):
        return [_scope(r, periods[r["id"]]) for r in sorted(rules, key=lambda r: r["id"])]

    if not purpose:
        return res("clarify", "missing-purpose",
                   options=sorted({_text(r, "purpose") for r in named} - {None}), scopes=scopes(named))
    if not as_of:
        return res("clarify", "missing-as-of")
    try:
        day = _date(as_of)
    except ValueError:
        return res("clarify", "invalid-as-of")
    for_purpose = [r for r in named if _text(r, "purpose") == purpose]
    # A rule without a purpose can be the one that counts, so never answer as if it did not exist.
    unscoped = in_question(r for r in named if value(r, "purpose") is None)
    if unscoped:
        return res("clarify", "purpose-not-stated", scopes=scopes(in_question(for_purpose) + unscoped),
                   note="The sources do not say what a listed rule is for. Ask which one applies.")
    if not for_purpose:
        return res("no_match", "unsupported-purpose")
    live = in_question(for_purpose)
    # Another version can have another name or purpose, and asking by one name must not hide it.
    seen = {r["id"] for r in for_purpose}

    def others(rules):
        return {r["id"]: r for r in in_question(rules) if r["id"] not in seen}

    if not live:
        moved = others(n for r in for_purpose for n in later_versions(r, records))
        more = {"replaced_by": [s | {"label": _text(moved[s["rule"]], "label")} for s in scopes(moved.values())]} if moved else {}
        before = others(o for r in for_purpose for o in earlier_versions(r, records))
        if before:
            more["replaces"] = [s | {"label": _text(before[s["rule"]], "label")} for s in scopes(before.values())]
        # The answer rests on these dates, and no source states them.
        if soft := [r for r in for_purpose if not periods[r["id"]].out_by_a_stated_date(day)]:
            more["scopes"] = scopes(soft)
        return res("no_match", "no-rule-in-effect", **more,
                   note="No approved rule covers this date for this purpose, so the members cannot be determined. This is not a count of zero.")
    # Versions that replaced a live rule, or that it replaced, count whatever their purpose is. Two rules that replaced the
    # same one can split its purposes, so there only one for the purpose asked about, or for none that is stated, counts.
    found = {r["id"]: r for r in live}
    while True:
        older = [o for r in found.values() for o in earlier_versions(r, records)]
        split = [n for r in for_purpose + older for n in later_versions(r, records) if _text(n, "purpose") in (purpose, None)]
        more = others([n for r in found.values() for n in later_versions(r, records)] + older + split)
        if more.keys() <= found.keys():
            break
        found |= more
    live = list(found.values())
    if any(periods[r["id"]].on(day) == "maybe" for r in live):
        return res("clarify", "period-not-stated", scopes=scopes(live),
                   note="The sources do not say which of these rules was in effect on this date. Ask which one applies.")
    if len(live) > 1:
        return res("clarify", "ambiguous", scopes=scopes(live))
    rule = live[0]
    excluded = {x for d in rule["dispositions"] for x in d["excluded"]}
    citations = sorted({(c["pin"]["family"], c["pin"]["source_id"], c["pin"]["revision"], c["pin"]["anchor"])
                        for c in rule["claims"] if c["id"] not in excluded})
    out = res("resolved", rule=rule["id"], purpose=purpose, as_of=as_of,
              label=_text(rule, "label"), definition=_text(rule, "definition"),
              approved_digest=snapshot["digest"],
              citations=[{"family": f, "source_id": s, "revision": v, "anchor": a} for f, s, v, a in citations])
    if not periods[rule["id"]].stated:
        out["period"] = periods[rule["id"]].record()
    if rows is not None and (unknown := members_need(rule, _by_id(snapshot)) or rows_need(rule, _by_id(snapshot), rows)):
        out["members_not_determined"] = unknown
    elif rows is not None:
        out["members"] = _members(rule, snapshot, rows, day)
    return out


def compare(expected_ids, observed_ids) -> dict:
    exp, obs = list(expected_ids), list(observed_ids)
    se, so = set(exp), set(obs)
    dup_e, dup_o = len(exp) - len(se), len(obs) - len(so)
    missing, unexpected = sorted(se - so), sorted(so - se)
    return {"envelope": "onkc.roster-compare/1", "expected_count": len(exp), "observed_count": len(obs),
            "expected_unique": len(se), "observed_unique": len(so), "duplicates": {"expected": dup_e,
                                                                                  "observed": dup_o},
            "equal": not missing and not unexpected and dup_e == 0 and dup_o == 0,
            "missing": missing, "unexpected": unexpected}
