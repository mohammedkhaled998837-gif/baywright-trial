"""How long stock waited between arriving and being booked in, month by month.

A receipt page says what is waiting now; it does not say how long the warehouse has been leaving
stock on the floor. A month whose receipts waited a day is a month that was staffed for its
deliveries, and a month whose receipts waited four is a month of stock that was not on a shelf,
could not be picked and could not be counted. The receipt carries the day it was created and the
day it was posted, so the wait is arithmetic over rows already on the record.

The month is the month the receipt was created in, which is when the stock arrived. A receipt that
was never posted is counted in the month it arrived and left out of the average: it has not waited
a number of days, it is still waiting.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import receiving, warehouse

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class WaitMonth:
    """One month of receipts: how many were posted, how long they waited, and the longest wait."""

    month: str
    posted: int
    waiting: int
    total_days: int
    longest: int

    @property
    def average_days(self) -> int:
        """What one posted receipt of that month waited on average, to the nearest day."""
        if self.posted == 0:
            return 0
        whole, remainder = divmod(self.total_days, self.posted)
        return whole + 1 if remainder * 2 >= self.posted else whole


def by_month(tx: Transaction, *, months: int | None = None) -> list[WaitMonth]:
    """Every month with a receipt in it, oldest month first.

    ``months`` keeps only the newest few, which is what a reader comparing this quarter with the
    last one asks for: the whole book is a year of rows nobody scrolls to the bottom of.
    """
    offset = warehouse.offset_hours(tx)
    running: dict[str, list[int]] = {}
    for receipt in receiving.list_receipts(tx, limit=MAX_ROWS):
        arrived = day_of(receipt.created_at, offset_hours=offset)
        month = f"{arrived.year:04d}-{arrived.month:02d}"
        row = running.setdefault(month, [0, 0, 0, 0])
        if receipt.posted_at is None:
            row[1] += 1
            continue
        days = max((day_of(receipt.posted_at, offset_hours=offset) - arrived).days, 0)
        row[0] += 1
        row[2] += days
        row[3] = max(row[3], days)
    rows = [
        WaitMonth(
            month=month,
            posted=counts[0],
            waiting=counts[1],
            total_days=counts[2],
            longest=counts[3],
        )
        for month, counts in sorted(running.items())
    ]
    if months is not None and months > 0:
        return rows[-months:]
    return rows


def worst(tx: Transaction) -> WaitMonth | None:
    """The month whose posted receipts waited longest on average, or nothing if none were posted."""
    months = [month for month in by_month(tx) if month.posted > 0]
    if not months:
        return None
    return min(months, key=lambda month: (-month.average_days, month.month))


def _share_of(part: int, whole: int) -> int:
    """A count's part of a whole in basis points, kept for the pages that divide by a count."""
    if whole == 0:
        return 0
    return Money(part).scaled(numerator=10_000, denominator=whole, rounding=Rounding.HALF_UP).cents
