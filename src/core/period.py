"""When a rule is in effect, from its own dates and from the rules that replace it.

Nothing here decides that a newer rule wins: only a sourced `replaces` claim links two versions. An end date that
no source states is worked out only from the start of the version that replaced the rule, and always says so.
"""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass

from .snapshot import effective_claims, values


@dataclass(frozen=True)
class Period:
    start: _dt.date | None
    end: _dt.date | None
    end_basis: str  # stated, worked-out, open (nothing replaced it) or unknown (replaced on an unstated date)
    replaced_by: tuple[str, ...] = ()
    start_inferred: bool = False  # no source gives the date in so many words
    end_inferred: bool = False  # the same, for the end itself or for the claims that it is worked out from
    # What the other versions still settle when a date of this one is unknown:
    not_before: _dt.date | None = None
    surely_until: _dt.date | None = None
    not_after: _dt.date | None = None

    @property
    def stated(self) -> bool:
        return self.start is not None and self.end_basis == "stated" and not (self.start_inferred or self.end_inferred)

    def on(self, day: _dt.date) -> str:
        """in, out, or maybe when the sources do not settle it."""
        if any(d and day < d for d in (self.start, self.not_before)) or any(d and day > d for d in (self.end, self.not_after)):
            return "out"
        if self.start is None:
            return "maybe"
        return "in" if self.end_basis != "unknown" or self.surely_until and day <= self.surely_until else "maybe"

    def out_by_a_stated_date(self, day: _dt.date) -> bool:
        """A source states the date that puts this day outside the period."""
        return bool(self.start and not self.start_inferred and day < self.start
                    or self.end and self.end_basis == "stated" and not self.end_inferred and day > self.end)

    def record(self) -> dict:
        basis = self.end_basis
        if self.end_inferred:
            basis = "inferred" if basis == "stated" else "worked-out-from-inferred"
        return ({"valid_from": str(self.start) if self.start else None, "valid_to": str(self.end) if self.end else None,
                 "valid_to_basis": basis} | ({"valid_from_basis": "inferred"} if self.start_inferred else {}))


def stated_date(rule: dict, predicate: str) -> _dt.date | None:
    """The one date in force. None if no source gives it, or while two sources disagree."""
    vs = values(rule, predicate)
    return _dt.date.fromisoformat(vs[0]["value"]) if len(vs) == 1 else None


def replaced(rule: dict) -> list[str]:
    return [v["id"] for v in values(rule, "replaces")]


def link_claims(new: dict, old: str) -> list[dict]:
    """The claims that say that a rule replaced another."""
    return [c for c in effective_claims(new) if (c["predicate"], c["object"].get("id")) == ("replaces", old)]


def _inferred(claims: list[dict]) -> bool:
    return bool(claims) and all(c["basis"] == "inferred" for c in claims)


def _date_inferred(rule: dict, predicate: str) -> bool:
    return _inferred([c for c in effective_claims(rule) if c["predicate"] == predicate])


def replacers(rule: dict, records: list[dict]) -> list[dict]:
    return sorted((r for r in records if rule["id"] in replaced(r)), key=lambda r: r["id"])


def later_versions(rule: dict, records: list[dict]) -> list[dict]:
    """Each rule that replaced this one, directly or through other rules."""
    found, todo = {}, [rule]
    while todo:
        for r in replacers(todo.pop(), records):
            if r["id"] not in found:
                found[r["id"]] = r
                todo.append(r)
    return [found[i] for i in sorted(found)]


def earlier_versions(rule: dict, records: list[dict]) -> list[dict]:
    """Each rule that this one replaced, directly or through other rules."""
    return [r for r in records if any(x["id"] == rule["id"] for x in later_versions(r, records))]


def _start_at_latest(rule: dict, records: list[dict]) -> _dt.date | None:
    """A rule starts no later than a version that replaced it."""
    later = [stated_date(r, "validFrom") for r in later_versions(rule, records)]
    return stated_date(rule, "validFrom") or min((d for d in later if d), default=None)


def _start_at_earliest(rule: dict, records: list[dict]) -> _dt.date | None:
    """A rule starts no earlier than a version that it replaced."""
    older = [stated_date(r, "validFrom") for r in earlier_versions(rule, records)]
    return max((d for d in older if d), default=None)


def _day_before(day: _dt.date | None) -> _dt.date | None:
    return day - _dt.timedelta(days=1) if day and day > _dt.date.min else None


def period(rule: dict, records: list[dict]) -> Period:
    start, end = stated_date(rule, "validFrom"), stated_date(rule, "validTo")
    newer = replacers(rule, records)
    known = {"replaced_by": tuple(r["id"] for r in newer), "start_inferred": start is not None and _date_inferred(rule, "validFrom"),
             "not_before": None if start else _start_at_earliest(rule, records)}
    if values(rule, "validTo"):
        return Period(start, end, "stated" if end else "unknown", end_inferred=end is not None and _date_inferred(rule, "validTo"), **known)
    if not newer:
        return Period(start, None, "open", **known)
    starts = [stated_date(r, "validFrom") for r in newer]
    if start and any(d and d <= start for d in starts):
        return Period(start, None, "unknown", **known)  # a version that starts on or before this one cannot give it an end
    if None not in starts and len(set(starts)) == 1 and _day_before(starts[0]):
        inferred = any(_date_inferred(r, "validFrom") or _inferred(link_claims(r, rule["id"])) for r in newer)
        return Period(start, _day_before(starts[0]), "worked-out", end_inferred=inferred, **known)
    latest = [_start_at_latest(r, records) for r in newer]
    until = _day_before(max(latest)) if None not in latest else None
    return Period(start, None, "unknown", **known, surely_until=_day_before(min(starts)) if None not in starts else None,
                  not_after=until if until and not (start and until < start) else None)
