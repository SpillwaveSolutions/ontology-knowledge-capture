"""resolve(snapshot, term, purpose, as_of) and compare(expected_ids, observed_ids)."""
from __future__ import annotations

import datetime as _dt

from .snapshot import value, values


def _rules(snapshot: dict) -> list[dict]:
    blocked = set(snapshot.get("blocked", []))
    return [r for r in snapshot["manifest"]["records"]
            if (r["type"] == "BusinessRule" or r["kind"] == "rule") and r["id"] not in blocked]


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


def _scope(rule: dict) -> dict:
    return {"rule": rule["id"], "purpose": value(rule, "purpose")["value"],
            "valid_from": value(rule, "validFrom")["value"], "valid_to": value(rule, "validTo")["value"]}


def _date_column(rule: dict, snapshot: dict) -> str | None:
    """The one xsd:date field on the class the rule applies to, if there is exactly one."""
    target = value(rule, "appliesTo")["id"]
    cols = []
    for r in snapshot["manifest"]["records"]:
        if r["kind"] != "datatype":
            continue
        dom, dt, f = value(r, "domain"), value(r, "datatype"), value(r, "field")
        if dom and dom["id"] == target and dt and dt["value"] == "xsd:date" and f:
            cols.append(f["value"].split(".")[-1])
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
    if not purpose:
        return res("clarify", "missing-purpose",
                   options=sorted({value(r, "purpose")["value"] for r in named}),
                   scopes=[_scope(r) for r in sorted(named, key=lambda r: r["id"])])
    if not as_of:
        return res("clarify", "missing-as-of")
    try:
        day = _date(as_of)
    except ValueError:
        return res("clarify", "invalid-as-of")
    for_purpose = [r for r in named if value(r, "purpose")["value"] == purpose]
    if not for_purpose:
        return res("no_match", "unsupported-purpose")
    live = [r for r in for_purpose
            if _date(value(r, "validFrom")["value"]) <= day <= _date(value(r, "validTo")["value"])]
    if not live:
        return res("no_match", "no-rule-in-effect",
                   note="No approved rule covers this date for this purpose, so the members cannot be determined. This is not a count of zero.")
    if len(live) > 1:
        return res("clarify", "ambiguous", scopes=[_scope(r) for r in sorted(live, key=lambda r: r["id"])])
    rule = live[0]
    excluded = {x for d in rule["dispositions"] for x in d["excluded"]}
    citations = sorted({(c["pin"]["family"], c["pin"]["source_id"], c["pin"]["revision"], c["pin"]["anchor"])
                        for c in rule["claims"] if c["id"] not in excluded})
    out = res("resolved", rule=rule["id"], purpose=purpose, as_of=as_of,
              label=value(rule, "label")["value"], definition=value(rule, "definition")["value"],
              approved_digest=snapshot["digest"],
              citations=[{"family": f, "source_id": s, "revision": v, "anchor": a} for f, s, v, a in citations])
    if rows is not None:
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
