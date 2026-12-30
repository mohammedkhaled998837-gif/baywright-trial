"""Receipts that were posted after the day they were expected, month by month.

A receipt page says what is waiting; it does not say how often a supplier's delivery was late in the
way the warehouse feels it, which is how long after the promised day the stock was actually booked
in. A month with two late receipts is a month of two phone calls, and a month with twenty is a
supplier whose promises are not worth planning around. The receipt carries the day it was expected
and the day it was posted, so the lateness is arithmetic over rows already on the record.

A receipt with no expected day is not late, it is unscheduled, and it is counted separately. A
receipt that was never posted is not late yet: it is still waiting, which is a different page.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import partners, receiving, warehouse

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class LateMonth:
    """One month of receipts: how many were promised a day, how many came late, and how late."""

    month: str
    promised: int
    late: int
    worst_days: int

    @property
    def share_basis_points(self) -> int:
        """The late receipts as a part of the ones that were promised a day."""
        if self.promised == 0:
            return 0
        return (
            Money(self.late)
            .scaled(numerator=BASIS_POINTS, denominator=self.promised, rounding=Rounding.HALF_UP)
            .cents
        )


def by_month(tx: Transaction, *, supplier: str | None = None) -> list[LateMonth]:
    """Every month with a promised receipt in it, oldest month first.

    ``supplier`` narrows the page to one supplier's deliveries, which is the question behind the
    page: not whether the warehouse is late, but whose promises the planner can build on.
    """
    offset = warehouse.offset_hours(tx)
    supplier_id = None if supplier is None else partners.require_by_code(tx, supplier).id
    running: dict[str, list[int]] = {}
    for receipt in receiving.list_receipts(tx, supplier_id=supplier_id, limit=MAX_ROWS):
        if receipt.expected_at is None or receipt.posted_at is None:
            continue
        posted_on = day_of(receipt.posted_at, offset_hours=offset)
        month = f"{posted_on.year:04d}-{posted_on.month:02d}"
        days = (posted_on - day_of(receipt.expected_at, offset_hours=offset)).days
        row = running.setdefault(month, [0, 0, 0])
        row[0] += 1
        if days > 0:
            row[1] += 1
            row[2] = max(row[2], days)
    return [
        LateMonth(month=month, promised=counts[0], late=counts[1], worst_days=counts[2])
        for month, counts in sorted(running.items())
    ]
