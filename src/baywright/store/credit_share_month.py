"""What part of each month's billing was given back in credit notes.

A credit page says what was given back each month; it does not say what part of the month's own
billing that was. A month that billed a thousand and gave back three hundred is a month that
produced seven hundred, and a book whose billing is growing while its credits grow faster is a book
buying revenue. The bills and the notes against them are both on the record.

The share is of the subtotal billed that month, before tax, because tax is never the warehouse's to
give back. A voided bill is left out of both sides: it was billed and unsaid.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import credit_notes, invoicing

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class CreditShareMonth:
    """One month: what it billed, what was given back, and the part that was."""

    month: str
    billed: Money
    credited: Money

    @property
    def share_basis_points(self) -> int:
        """The credited money as a part of the month's billing."""
        if self.billed.cents == 0:
            return 0
        return (
            Money(self.credited.cents)
            .scaled(
                numerator=BASIS_POINTS, denominator=self.billed.cents, rounding=Rounding.HALF_UP
            )
            .cents
        )


def by_month(tx: Transaction) -> list[CreditShareMonth]:
    """Every month with a live bill in it, oldest month first."""
    billed: dict[str, int] = {}
    month_of: dict[str, str] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        month = f"{invoice.period_end.year:04d}-{invoice.period_end.month:02d}"
        month_of[invoice.id] = month
        billed[month] = billed.get(month, 0) + invoice.subtotal.cents
    credited: dict[str, int] = {}
    for credit in credit_notes.credit_notes(tx, limit=MAX_ROWS):
        if credit.invoice_id not in month_of:
            continue
        month = month_of[credit.invoice_id]
        credited[month] = credited.get(month, 0) + credit.amount.cents
    return [
        CreditShareMonth(month=month, billed=Money(cents), credited=Money(credited.get(month, 0)))
        for month, cents in sorted(billed.items())
    ]
