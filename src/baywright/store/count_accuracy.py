"""How well the shelves agree with the ledger, location by location.

A cycle count finds the truth about one location on one day, and then everybody goes back to
work. The interesting fact is not the count, it is the pattern: the aisle that disagrees every
time somebody walks it, and the one that has not disagreed in a year. Without that, the same
locations get counted again and the same ones never do.

So this reads the posted counts back per location: how many were taken, how many lines were
found short or over, and the net variance in units. A location that keeps coming up short is
where the losses are, and it is the place to walk next.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import CountStatus
from baywright.store import counting, locations

MAX_COUNTS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class LocationAccuracy:
    """One location's counts in a window: how many, how far off, and which way."""

    location: str
    counts: int
    lines: int
    short_lines: int
    over_lines: int
    net: Quantity

    @property
    def accuracy(self) -> float:
        """The share of counted lines that agreed with the ledger."""
        if self.lines == 0:
            return 1.0
        return (self.lines - self.short_lines - self.over_lines) / self.lines


def _window(period_start: date, period_end: date) -> tuple[datetime, datetime]:
    """The half-open instant range a period of days covers, in UTC."""
    return (
        datetime.combine(period_start, time.min, tzinfo=timezone.utc),
        datetime.combine(period_end, time.min, tzinfo=timezone.utc),
    )


def report(tx: Transaction, *, period_start: date, period_end: date) -> list[LocationAccuracy]:
    """Every location counted in the window, the least accurate first."""
    start, end = _window(period_start, period_end)
    found: dict[str, dict[str, int]] = {}
    for count in counting.list_counts(tx, status=CountStatus.POSTED, limit=MAX_COUNTS):
        if count.posted_at is None:
            continue
        if not (start <= count.posted_at < end):
            continue
        place = locations.require(tx, count.location_id)
        bucket = found.setdefault(
            place.code, {"counts": 0, "lines": 0, "short": 0, "over": 0, "net": 0}
        )
        bucket["counts"] += 1
        for line in counting.lines_of(tx, count.id):
            variance = line.variance_milli
            if variance is None:
                continue
            bucket["lines"] += 1
            bucket["net"] += variance
            if variance < 0:
                bucket["short"] += 1
            elif variance > 0:
                bucket["over"] += 1
    return sorted(
        [
            LocationAccuracy(
                location=code,
                counts=bucket["counts"],
                lines=bucket["lines"],
                short_lines=bucket["short"],
                over_lines=bucket["over"],
                net=Quantity(bucket["net"]),
            )
            for code, bucket in found.items()
        ],
        key=lambda entry: (entry.accuracy, entry.location),
    )
