"""resolve(snapshot, term, purpose, as_of) and compare(expected_ids, observed_ids)."""
from __future__ import annotations

import datetime as _dt

from .members import count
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


def _text(rule: dict, predicate: str):
    """A value, or None if no source gives it."""
    v = value(rule, predicate)
    return v["value"] if v else None


def _place(table: dict) -> str:
    return f"{table['pin']['relative_path']}#{table['pin']['anchor']}"


def _scope(rule: dict, p: Period) -> dict:
    out = {"rule": rule["id"], "purpose": _text(rule, "purpose")} | p.record()
    if p.stated:
        del out["valid_to_basis"]
    else:
        out["label"] = _text(rule, "label")
    return out


def resolve(snapshot: dict | None, term: str, purpose: str | None, as_of: str | None,
            approved: bool, rows: list[dict] | None = None, tables: list[dict] | None = None) -> dict:
    """`tables` holds the entries of the snapshot's `rows`. `rows` gives only the rows of a snapshot with one table."""
    if rows is not None:
        tables = [{"rows": rows}]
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
        return res("no_match", "unknown-term", approved_terms=sorted({n for r in _rules(snapshot) for n in _names(r)}),
                   note="Names must match exactly. Use a listed one only if it is the user's own term with another spelling. If not, ask.")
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
    if tables is not None:
        got = count(rule, records, tables, day)
        if "needs" in got:
            out["members_not_determined"] = got["needs"]
        else:
            out["members"] = got["members"]
            if "pin" in got["from"]:
                out["members_from"] = _place(got["from"])
            if got["other_tables"]:
                out["other_tables_that_fit"] = [_place(t) for t in got["other_tables"]]
            if got["dated_by"]:
                out["members_dated_by"] = got["dated_by"]
            if got["other_date_columns"]:
                out["other_date_columns"] = got["other_date_columns"]
            if got["other_statuses"]:
                out["statuses_not_counted"] = got["other_statuses"]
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
