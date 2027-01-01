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

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import bill_totals
from baywright.store.report_shares import share_of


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
        return share_of(self.voided, self.issued)


def by_month(tx: Transaction) -> list[VoidMonth]:
    """Every month with a bill in it, oldest month first."""
    totals = bill_totals.voids(tx, bill_totals.month)
    return [
        VoidMonth(month, row.issued, row.affected, Money(row.cents))
        for month, row in sorted(totals.items())
    ]


def worst(tx: Transaction) -> VoidMonth | None:
    """The month that voided the largest part of its bills, or nothing if no bill was voided."""
    months = [month for month in by_month(tx) if month.voided > 0]
    if not months:
        return None
    return min(months, key=lambda month: (-month.share_basis_points, month.month))
