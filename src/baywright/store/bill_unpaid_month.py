"""
What part of each month's billing has still not been paid.

A revenue page says what was billed and an open-bills page says what is owed now; neither says
whether a month's bills were paid. A month that billed a thousand and has collected two hundred
is a month that was sold on credit that is not working, and the same thousand collected in full
is a month that funded the next one. The bills and the payments against them are both on the
record.

The share is of the total billed, with tax, because the customer owes the tax as well as the
work. A voided bill is left out of both sides: it was billed and unsaid.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import invoicing, payments

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class UnpaidMonth:
    """One month of billing: what it billed, what was paid, and the part that was not."""

    month: str
    billed: Money
    paid: Money

    @property
    def unpaid(self) -> Money:
        """What is still owed on that month's bills."""
        return Money(self.billed.cents - self.paid.cents)

    @property
    def share_basis_points(self) -> int:
        """The unpaid money as a part of the month's billing."""
        if self.billed.cents == 0:
            return 0
        return (
            Money(max(self.unpaid.cents, 0))
            .scaled(
                numerator=BASIS_POINTS, denominator=self.billed.cents, rounding=Rounding.HALF_UP
            )
            .cents
        )


def by_month(tx: Transaction) -> list[UnpaidMonth]:
    """Every month with a live bill in it, oldest month first."""
    billed: dict[str, int] = {}
    month_of: dict[str, str] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        month = f"{invoice.period_end.year:04d}-{invoice.period_end.month:02d}"
        month_of[invoice.id] = month
        billed[month] = billed.get(month, 0) + invoice.total.cents
    paid: dict[str, int] = {}
    for payment in payments.payments(tx, limit=MAX_ROWS):
        if payment.invoice_id not in month_of:
            continue
        month = month_of[payment.invoice_id]
        paid[month] = paid.get(month, 0) + payment.amount.cents
    return [
        UnpaidMonth(month=month, billed=Money(cents), paid=Money(paid.get(month, 0)))
        for month, cents in sorted(billed.items())
    ]
