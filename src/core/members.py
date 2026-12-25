"""Who counts under a rule: the member list, or what is missing for one.

A list that could be wrong is never returned. `count` names each thing that the claims or the table leave open, so that
`resolve` and `export` treat the same rule in the same way.
"""
from __future__ import annotations

import datetime as _dt
import re
import unicodedata

from .snapshot import effective_claims, value

XSD = "http://www.w3.org/2001/XMLSchema#"
# Types that say whether a column holds a date. Any other type, such as `timestamp`, could hide the date that counts.
KNOWN_TYPES = frozenset("xsd:" + t for t in (
    "date", "dateTime", "dateTimeStamp", "time", "duration", "dayTimeDuration", "yearMonthDuration", "string", "normalizedString", "token",
    "language", "Name", "NCName", "NMTOKEN", "anyURI", "boolean", "decimal", "integer", "int", "long", "short", "byte", "nonNegativeInteger",
    "positiveInteger", "nonPositiveInteger", "negativeInteger", "unsignedInt", "unsignedLong", "unsignedShort", "unsignedByte", "float",
    "double", "hexBinary", "base64Binary", "ID", "IDREF", "ENTITY", "QName", "NOTATION"))
LOOKS_LIKE_A_DATE = re.compile(r"\d{4}-\d\d-\d\d([T ]\d\d:\S*)?|\d{1,2}/\d{1,2}/\d{4}")


class InvalidRowDate(ValueError):
    """A row that counts has a value that is not a date, so no member list is safe."""


def row_date(s: str) -> _dt.date:
    try:
        return _dt.date.fromisoformat(s)
    except ValueError:
        raise InvalidRowDate(s) from None


def _text(record: dict, predicate: str):
    v = value(record, predicate)
    return v["value"] if v else None


def _target(record: dict, predicate: str) -> str | None:
    v = value(record, predicate)
    return v["id"] if v else None


def _columns(rule: dict, records: list[dict], *types: str) -> list[dict]:
    """The columns of the class that the rule applies to: those with one of these types, or all of them."""
    return [r for r in records if r["kind"] == "datatype" and _target(r, "domain") == _target(rule, "appliesTo") and (not types or _type(r) in types)]


def _type(column: dict) -> str | None:
    t = _text(column, "datatype")
    return "xsd:" + t.removeprefix(XSD) if t and t.startswith(XSD) else t


def _last(field: str) -> str:
    return field.split(".")[-1]


def date_column(rule: dict, records: list[dict]) -> str | None:
    """The one xsd:date column of the class that the rule applies to, if there is exactly one."""
    cols = {_last(_text(r, "field")) for r in _columns(rule, records, "xsd:date") if _text(r, "field")}
    return cols.pop() if len(cols) == 1 else None


def rule_needs(rule: dict, records: list[dict]) -> list[str]:
    """What the rule itself needs, whatever the table holds."""
    by = {r["id"]: r for r in records}
    out = [p for p in ("appliesTo", "allowedStatus", "statusBy", "distinctBy") if value(rule, p) is None]
    return out + [f"{p} column" for p in ("statusBy", "distinctBy") if p not in out
                  and (_target(rule, p) not in by or _text(by[_target(rule, p)], "field") is None)]


def _date_needs(rule: dict, records: list[dict]) -> list[str]:
    """A list counts a row from its date on. If it is not clear which column holds that date, a list would silently
    count members who start later."""
    out, dates = [], _columns(rule, records, "xsd:date")
    if len({_last(_text(r, "field") or "") for r in dates}) > 1:
        out.append("which date column counts")
    elif any(_text(r, "field") is None for r in dates) or not dates and _columns(rule, records, "xsd:dateTime", "xsd:dateTimeStamp"):
        out.append("date column")
    used = {_target(rule, "statusBy"), _target(rule, "distinctBy")}
    if any(r["id"] not in used and _type(r) not in KNOWN_TYPES for r in _columns(rule, records)):
        out.append("column type")
    return out


def _claimed(rule: dict, records: list[dict]) -> dict[str, str]:
    """The table columns that the claims name for this rule."""
    by = {r["id"]: r for r in records}
    out = {p: _last(_text(by[_target(rule, p)], "field")) for p in ("statusBy", "distinctBy")}
    return out | ({"date": d} if (d := date_column(rule, records)) else {})


def _place(field: str) -> str:
    """Where the claims say that a column is: `membership` for `membership.status`."""
    return field.rpartition(".")[0]


def _pinned_in(columns: list[dict]) -> set[str]:
    """The files that name these columns."""
    return {c["pin"]["relative_path"] for r in columns for c in effective_claims(r) if c["predicate"] == "field"}


def _own_table(rule: dict, records: list[dict], tables: list[dict]) -> tuple[list[dict], list[str]]:
    """The table that is the rule's and then the others that have its columns, or why there is none."""
    claimed = _claimed(rule, records)
    fits = [t for t in tables if t["rows"] and all(any(c in row for row in t["rows"]) for c in claimed.values())]
    if not fits:
        if len(tables) != 1:
            return [], ["table with the claimed columns" if tables else "table"]
        seen = {c for row in tables[0]["rows"] for c in row}
        return [], [f"{p} column in the table" for p, c in claimed.items() if c not in seen] if seen else ["rows in the table"]
    # Another class can have columns of the same names, so a fit alone does not show whose table it is.
    mine = [r for r in records if r["id"] in (_target(rule, "statusBy"), _target(rule, "distinctBy")) or r in _columns(rule, records, "xsd:date")]
    places = {_place(_text(r, "field")) for r in mine if _text(r, "field")}
    others: dict = {}
    for r in records:
        if r["kind"] == "datatype" and _text(r, "field") and _target(r, "domain") != _target(rule, "appliesTo") and r not in mine:
            place = _place(_text(r, "field"))
            if not place or place not in places:
                others.setdefault(_target(r, "domain"), []).append(r)

    def rivals(t):
        have = {c for row in t["rows"] for c in row}
        names = {k: {_last(_text(r, "field")) for r in cols} for k, cols in others.items()}
        return [others[k] for k, n in names.items() if n <= have or set(claimed.values()) <= n]

    # A table without rows does not show its columns here, so it can be the rule's own.
    empty = [t for t in tables if not t["rows"]]
    if len(fits) == 1 and not empty and not rivals(fits[0]):
        return fits, []
    # The file that names the rule's columns settles it, if it has one table and names no other class's columns.
    home = _pinned_in(mine)
    near = [t for t in fits + empty if t.get("pin", {}).get("relative_path") in home]
    if len(near) == 1 and near[0]["rows"] and not any(home & _pinned_in(cols) for cols in rivals(near[0])):
        return near + [t for t in fits if t is not near[0]], []
    return [], ["which table counts"]


def _plain(text: str) -> str:
    """Text without spaces and Markdown marks: `Active` for `**Active** `. Other signs stay: `A-` is not `A`."""
    return re.sub(r"[\s*_~`]", "", unicodedata.normalize("NFKC", text))


def _letters(status: str) -> str:
    return _plain(status).casefold()


def count(rule: dict, records: list[dict], tables: list[dict], day: _dt.date) -> dict:
    """{"members", "rows", "from", "other_tables", "dated_by", "other_date_columns", "other_statuses"} for this day, or {"needs"}: what is missing for a list.
    Each table is an entry of the snapshot's `rows`: its rows, and the pin of its source."""
    if needs := rule_needs(rule, records) or _date_needs(rule, records):
        return {"needs": needs}
    own, needs = _own_table(rule, records, tables)
    if needs:
        return {"needs": needs}
    rows = own[0]["rows"]
    columns = _claimed(rule, records)
    status, key, date = columns["statusBy"], columns["distinctBy"], columns.get("date")
    allowed = set(_text(rule, "allowedStatus"))
    alike = {_letters(a) for a in allowed}
    if any(not r.get(status) for r in rows):
        needs.append("statusBy value missing in at least one row")
    if any(r.get(status) and r[status] not in allowed and _letters(r[status]) in alike for r in rows):
        needs.append("statusBy value with the spelling of the rule")
    counted = [r for r in rows if r.get(status) in allowed]
    if date and any(not r.get(date) for r in counted):
        needs.append("date value missing in at least one row that counts")
    others = sorted({c for r in rows for c, v in r.items() if c not in columns.values() and LOOKS_LIKE_A_DATE.fullmatch(str(v))})
    if others and not date:
        needs.append("date column")
    if needs:
        return {"needs": needs}
    # A row counts only from its date on: a registration that starts later does not exist yet.
    live = [r for r in counted if not date or row_date(r[date]) <= day]
    if any(not r.get(key) for r in live):
        return {"needs": ["distinctBy value missing in at least one row that counts"]}
    members = {r[key] for r in live}
    if len({_plain(m) for m in members}) < len(members):
        return {"needs": ["distinctBy value with one spelling for each member"]}
    return {"members": sorted(members), "rows": rows, "from": own[0], "other_tables": own[1:], "dated_by": date, "other_date_columns": others,
            "other_statuses": sorted({r[status] for r in rows} - allowed)}
