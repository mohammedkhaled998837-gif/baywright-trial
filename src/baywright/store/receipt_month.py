"""How many receipts arrived each month, and how many of them were posted.

A receipt page says what is waiting to be put away; it does not say how much stock arrived in a
month or how much of it was actually booked in. A month of forty receipts with thirty posted is a
month of ten trucks whose stock is on the floor and not on a shelf, and the difference is invisible
in a count of open receipts alone. The receipts carry the day they were created and the day they
were posted, so the split is arithmetic over rows already on the record.

The month is the month the receipt was created in, which is when the stock arrived, not the month
somebody got round to posting it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import receiving

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class ReceiptMonth:
    """One month of receipts: how many arrived and how many were posted."""

    month: str
    receipts: int
    posted: int

    @property
    def posted_share_basis_points(self) -> int:
        """The posted receipts as a part of the ones that arrived that month."""
        if self.receipts == 0:
            return 0
        return (
            Money(self.posted)
            .scaled(numerator=BASIS_POINTS, denominator=self.receipts, rounding=Rounding.HALF_UP)
            .cents
        )


def by_month(tx: Transaction) -> list[ReceiptMonth]:
    """Every month with a receipt in it, oldest month first."""
    running: dict[str, list[int]] = {}
    for receipt in receiving.list_receipts(tx, limit=MAX_ROWS):
        month = f"{receipt.created_at.year:04d}-{receipt.created_at.month:02d}"
        row = running.setdefault(month, [0, 0])
        row[0] += 1
        if receipt.posted_at is not None:
            row[1] += 1
    return [
        ReceiptMonth(month=month, receipts=counts[0], posted=counts[1])
        for month, counts in sorted(running.items())
    ]


def worst(tx: Transaction) -> ReceiptMonth | None:
    """The month that left the largest part of its receipts unposted, or nothing if none arrived."""
    months = by_month(tx)
    if not months:
        return None
    return min(months, key=lambda month: (month.posted_share_basis_points, month.month))
