"""What is still owed from each month the warehouse billed for.

An aging page answers how late the money is; a revenue page answers what was billed. Neither says
which months the warehouse is still waiting on, and that is the question a collections week starts
with: a month from last spring with a third of it open is a different problem from last month's
bills that simply are not due yet.

The month is the month the bill's period ended in, which is the month the work was done. The share
is of what those months billed, so a month that collected almost everything reads as a month that
collected almost everything and not as a large number next to small ones.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import balance, invoicing

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class MonthOpen:
    """One month of billing, what it charged and what is still owed from it."""

    month: str
    bills: int
    billed: Money
    open: Money

    @property
    def collected(self) -> int:
        """The part of the month that has come in, in basis points."""
        if self.billed.cents == 0:
            return 0
        return (
            Money(self.billed.cents - self.open.cents)
            .scaled(
                numerator=BASIS_POINTS, denominator=self.billed.cents, rounding=Rounding.HALF_UP
            )
            .cents
        )


def by_month(tx: Transaction) -> list[MonthOpen]:
    """Every month with a live bill, oldest month first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        month = f"{invoice.period_end.year:04d}-{invoice.period_end.month:02d}"
        row = running.setdefault(month, [0, 0, 0])
        row[0] += 1
        row[1] += invoice.subtotal.cents
        row[2] += balance.outstanding_of(tx, invoice.id).cents
    return [
        MonthOpen(
            month=month,
            bills=counts[0],
            billed=Money(counts[1]),
            open=Money(max(0, counts[2])),
        )
        for month, counts in sorted(running.items())
    ]


def total_open(tx: Transaction) -> Money:
    """What every month still owes, added up."""
    return sum_money([row.open for row in by_month(tx)])
