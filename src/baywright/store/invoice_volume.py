"""How many bills each month issued, and what they carried.

A revenue page says what was billed; it does not say how much work the billing was. A month of two
large bills and a month of forty small ones can bill the same money and cost very different amounts
to produce, and the count is the only number that shows the difference over time. The bills are on
the record, so the count and the money are arithmetic over the same rows.

The month is the month the billed period ended in, which is the month the work happened. The
average is per bill, so a month whose bills got smaller while the count stayed the same is visible
as a fall in the average rather than as a quiet month.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class BillMonth:
    """One month of billing: how many bills and what they carried."""

    month: str
    bills: int
    charged: Money

    @property
    def average(self) -> Money:
        """What one bill of that month carried on average."""
        if self.bills == 0:
            return Money(0)
        return Money(self.charged.cents).scaled(
            numerator=1, denominator=self.bills, rounding=Rounding.HALF_UP
        )


def by_month(tx: Transaction) -> list[BillMonth]:
    """Every month with a live bill in it, oldest month first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        month = f"{invoice.period_end.year:04d}-{invoice.period_end.month:02d}"
        row = running.setdefault(month, [0, 0])
        row[0] += 1
        row[1] += invoice.subtotal.cents
    return [
        BillMonth(month=month, bills=counts[0], charged=Money(counts[1]))
        for month, counts in sorted(running.items())
    ]
