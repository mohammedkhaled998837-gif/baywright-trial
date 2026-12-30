"""How many bills each month lost to a void, and what money came off the book.

A void rate over the whole book is an average that hides its own history: a bad week followed by
four good months reads as a healthy book, and a month that suddenly voids a fifth of its bills reads
as a small rise in a percentage. The month is the month the bill's period ended in, which is when
the work being billed happened, so a run that priced a period too early shows up in the month it
was billed for rather than the month somebody noticed.

The share is of the bills issued for that month, not of the money, because a void is a mistake made
per bill and one large bill voided is not the same problem as twenty small ones.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class VoidMonth:
    """One month of billing: how many bills, how many were voided, and what that cost."""

    month: str
    issued: int
    voided: int
    lost: Money

    @property
    def share_basis_points(self) -> int:
        """The voided bills as a part of the ones issued that month."""
        if self.issued == 0:
            return 0
        return (
            Money(self.voided)
            .scaled(numerator=BASIS_POINTS, denominator=self.issued, rounding=Rounding.HALF_UP)
            .cents
        )


def by_month(tx: Transaction) -> list[VoidMonth]:
    """Every month with a bill in it, oldest month first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        month = f"{invoice.period_end.year:04d}-{invoice.period_end.month:02d}"
        row = running.setdefault(month, [0, 0, 0])
        row[0] += 1
        if invoice.voided_at is not None:
            row[1] += 1
            row[2] += invoice.total.cents
    return [
        VoidMonth(month=month, issued=counts[0], voided=counts[1], lost=Money(counts[2]))
        for month, counts in sorted(running.items())
    ]


def worst(tx: Transaction) -> VoidMonth | None:
    """The month that voided the largest part of its bills, or nothing if no bill was voided."""
    months = [month for month in by_month(tx) if month.voided > 0]
    if not months:
        return None
    return min(months, key=lambda month: (-month.share_basis_points, month.month))
