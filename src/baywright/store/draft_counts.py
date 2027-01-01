"""
The counts that were opened and never finished.

A cycle count is a promise that somebody walked that place and checked it. Left in draft it
is the opposite: the place was picked to be counted, the lines were written from the ledger,
and then the walk stopped - so the stock is still unverified and the count list still says
work is in hand.

Each draft count is listed with how long it has been open and how many of its lines have
been counted, the oldest first, because a count opened three weeks ago is not a count that
will be finished.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from baywright.db.connection import Transaction
from baywright.spec.enums import CountStatus
from baywright.store import counting, locations, support, warehouse
from baywright.store.history import historical


@dataclass(frozen=True, slots=True)
class DraftCount:
    """One draft count: where it is, how long it has been open and how far it got."""

    number: str
    place: str
    opened_on: date
    days: int
    lines: int
    counted: int

    @property
    def done(self) -> bool:
        """Whether every line has been counted but the count was never posted."""
        return self.lines > 0 and self.counted >= self.lines


@dataclass(frozen=True, slots=True)
class DraftCounts:
    """Every count still in draft, the oldest first."""

    as_of: date
    rows: list[DraftCount]

    @property
    def lines(self) -> int:
        """How many lines are waiting to be counted."""
        return sum(row.lines - row.counted for row in self.rows)

    @property
    def ready(self) -> int:
        """How many drafts have every line counted and only need posting."""
        return sum(1 for row in self.rows if row.done)


@historical
def report(tx: Transaction, *, as_of: date, limit: int | None = None) -> DraftCounts:
    """Read the draft counts and measure how long each has been open."""
    support.check_page_size(limit)
    places = {place.id: place.code for place in locations.list_locations(tx)}
    rows: list[DraftCount] = []
    for count in counting.list_counts(tx, status=CountStatus.DRAFT, limit=limit):
        lines = counting.lines_of(tx, count.id)
        opened = warehouse.calendar_day(tx, count.created_at)
        rows.append(
            DraftCount(
                number=count.number,
                place=places.get(count.location_id, count.location_id),
                opened_on=opened,
                days=max((as_of - opened).days, 0),
                lines=len(lines),
                counted=sum(1 for line in lines if line.is_counted),
            )
        )
    rows.sort(key=lambda row: (-row.days, row.number))
    return DraftCounts(as_of=as_of, rows=rows)
