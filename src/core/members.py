"""Who counts under a rule: the member list, or what is missing for one.

A list that could be wrong is never returned. `count` names each thing that the claims or the table leave open, so that
`resolve` and `export` treat the same rule in the same way.
"""
from __future__ import annotations

import datetime as _dt
import re

from .snapshot import value

XSD = "http://www.w3.org/2001/XMLSchema#"
# Types that say whether a column holds a date. Any other type, such as `timestamp`, could hide the date that counts.
KNOWN_TYPES = frozenset("xsd:" + t for t in (
    "date", "dateTime", "dateTimeStamp", "time", "duration", "dayTimeDuration", "yearMonthDuration", "string", "normalizedString", "token",
    "language", "Name", "NCName", "NMTOKEN", "anyURI", "boolean", "decimal", "integer", "int", "long", "short", "byte", "nonNegativeInteger",
    "positiveInteger", "nonPositiveInteger", "negativeInteger", "unsignedInt", "unsignedLong", "unsignedShort", "unsignedByte", "float",
    "double", "hexBinary", "base64Binary"))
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
    cols = [_last(_text(r, "field")) for r in _columns(rule, records, "xsd:date") if _text(r, "field")]
    return cols[0] if len(cols) == 1 else None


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
    if len(dates) > 1:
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


def _source(rule: dict, records: list[dict]) -> str:
    """Where the claims say that the status column is: `membership` for `membership.status`."""
    return _text(next(r for r in records if r["id"] == _target(rule, "statusBy")), "field").rpartition(".")[0]


def _missing(columns: dict[str, str], table: list[dict]) -> list[str]:
    # A table without rows does not show its columns, so it can be any rule's table.
    return [p for p, c in columns.items() if table and all(c not in row for row in table)]


def _own_table(rule: dict, records: list[dict], tables: list[list[dict]]) -> tuple[list[dict] | None, list[str]]:
    """The one table that has the rule's columns, or why there is none."""
    def fits(r):
        return [i for i, t in enumerate(tables) if not _missing(_claimed(r, records), t)]

    mine = fits(rule)
    if not mine:
        if len(tables) == 1:
            return None, [f"{p} column in the table" for p in _missing(_claimed(rule, records), tables[0])]
        return None, ["table with the claimed columns" if tables else "table"]
    # Two rules about different sources cannot both own the only table that fits.
    rival = any(r["kind"] == "rule" and not rule_needs(r, records) and _target(r, "appliesTo") != _target(rule, "appliesTo")
                and _source(r, records) != _source(rule, records) and fits(r) == mine for r in records)
    if len(mine) > 1 or rival:
        return None, ["which table counts"]
    return tables[mine[0]], []


def count(rule: dict, records: list[dict], tables: list[list[dict]], day: _dt.date) -> dict:
    """{"members", "rows", "dated_by", "other_date_columns"} for this day, or {"needs"}: what is missing for a list."""
    if needs := rule_needs(rule, records) or _date_needs(rule, records):
        return {"needs": needs}
    rows, needs = _own_table(rule, records, tables)
    if needs:
        return {"needs": needs}
    columns = _claimed(rule, records)
    status, key, date = columns["statusBy"], columns["distinctBy"], columns.get("date")
    allowed = set(_text(rule, "allowedStatus"))
    alike = {a.strip().casefold() for a in allowed}
    if any(not r.get(status) for r in rows):
        needs.append("statusBy value in each row")
    if any(r.get(status) and r[status] not in allowed and r[status].strip().casefold() in alike for r in rows):
        needs.append("statusBy value with the spelling of the rule")
    counted = [r for r in rows if r.get(status) in allowed]
    if date and any(not r.get(date) for r in counted):
        needs.append("date value in each row that counts")
    others = sorted({c for r in rows for c, v in r.items() if c not in columns.values() and LOOKS_LIKE_A_DATE.fullmatch(str(v))})
    if others and not date:
        needs.append("date column")
    if needs:
        return {"needs": needs}
    # A row counts only from its date on: a registration that starts later does not exist yet.
    live = [r for r in counted if not date or row_date(r[date]) <= day]
    if any(not r.get(key) for r in live):
        return {"needs": ["distinctBy value in each row that counts"]}
    return {"members": sorted({r[key] for r in live}), "rows": rows, "dated_by": date, "other_date_columns": others}
