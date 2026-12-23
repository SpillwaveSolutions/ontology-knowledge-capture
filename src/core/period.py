"""When a rule is in effect, from its own dates and from the rules that replace it.

Nothing here decides that a newer rule wins: only a sourced `replaces` claim links two versions. An end date that
no source states is worked out only from the start of the version that replaced the rule, and always says so.
"""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass

from .snapshot import values


@dataclass(frozen=True)
class Period:
    start: _dt.date | None
    end: _dt.date | None
    end_basis: str  # stated, worked-out, open (nothing replaced it) or unknown (replaced on an unstated date)
    replaced_by: tuple[str, ...] = ()
    not_before: _dt.date | None = None  # the start of the version that it replaced, if its own start is not stated

    @property
    def stated(self) -> bool:
        return self.start is not None and self.end_basis == "stated"

    def on(self, day: _dt.date) -> str:
        """in, out, or maybe when the sources do not settle it."""
        if self.end and day > self.end or self.start and day < self.start or self.not_before and day < self.not_before:
            return "out"
        return "maybe" if self.start is None or self.end_basis == "unknown" else "in"

    def record(self) -> dict:
        return {"valid_from": str(self.start) if self.start else None, "valid_to": str(self.end) if self.end else None,
                "valid_to_basis": self.end_basis}


def stated_date(rule: dict, predicate: str) -> _dt.date | None:
    """The one date in force. None if no source gives it, or while two sources disagree."""
    vs = values(rule, predicate)
    return _dt.date.fromisoformat(vs[0]["value"]) if len(vs) == 1 else None


def replaced(rule: dict) -> list[str]:
    return [v["id"] for v in values(rule, "replaces")]


def period(rule: dict, records: list[dict]) -> Period:
    start, end = stated_date(rule, "validFrom"), stated_date(rule, "validTo")
    newer = sorted((r for r in records if rule["id"] in replaced(r)), key=lambda r: r["id"])
    ids = tuple(r["id"] for r in newer)
    before = None
    if start is None:
        old = [stated_date(r, "validFrom") for r in records if r["id"] in replaced(rule)]
        before = max((d for d in old if d), default=None)
    if values(rule, "validTo"):
        return Period(start, end, "stated" if end else "unknown", ids, before)
    if not newer:
        return Period(start, None, "open", ids, before)
    starts = {stated_date(r, "validFrom") for r in newer}
    only = next(iter(starts)) if len(starts) == 1 else None
    # A version that starts on or before this one cannot give it an end.
    if only and not (start and only <= start):
        return Period(start, only - _dt.timedelta(days=1), "worked-out", ids, before)
    return Period(start, None, "unknown", ids, before)
