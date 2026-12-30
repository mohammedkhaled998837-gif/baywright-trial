"""What the fees added after issue came to, month by month.

A fee-mix page says what the fees were for and a total says what they came to; neither says whether
they are growing. Fees added after issue are the part of the bill the rate card missed, and a month
where they doubled is a month the rate card stopped describing the work - which is a decision to
make about the card, not about the customer.

The month is the month the fee was charged in, not the month of the bill it was charged on: the
question is when the warehouse discovered the work, and the bill may be older than that. The share
is against what the bills of the same month charged, which is the only comparison the page can make
without inventing a period the fees do not belong to.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import fees, invoicing

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class FeeMonth:
    """One month of fees added after issue, and what the bills of that month charged."""

    month: str
    fees: int
    amount: Money
    billed: Money

    @property
    def share(self) -> int:
        """The fees as a part of that month's billed money, in basis points."""
        if self.billed.cents == 0:
            return 0
        return (
            Money(self.amount.cents)
            .scaled(
                numerator=BASIS_POINTS, denominator=self.billed.cents, rounding=Rounding.HALF_UP
            )
            .cents
        )


def _billed_by_month(tx: Transaction) -> dict[str, int]:
    """What the live bills of each month charged, by the month the period ended in."""
    found: dict[str, int] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        month = f"{invoice.period_end.year:04d}-{invoice.period_end.month:02d}"
        found[month] = found.get(month, 0) + invoice.subtotal.cents
    return found


def by_month(tx: Transaction) -> list[FeeMonth]:
    """Every month with a fee added in it, oldest month first."""
    billed = _billed_by_month(tx)
    running: dict[str, list[int]] = {}
    for fee in fees.fees(tx, limit=MAX_ROWS):
        month = f"{fee.charged_on.year:04d}-{fee.charged_on.month:02d}"
        row = running.setdefault(month, [0, 0])
        row[0] += 1
        row[1] += fee.amount.cents
    return [
        FeeMonth(
            month=month,
            fees=counts[0],
            amount=Money(counts[1]),
            billed=Money(billed.get(month, 0)),
        )
        for month, counts in sorted(running.items())
    ]


def total(tx: Transaction) -> Money:
    """What every fee added after issue came to."""
    return sum_money([row.amount for row in by_month(tx)])
