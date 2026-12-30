"""How much of each month's billing had to be given back.

A credit-mix page says why the notes were given and a credit-size page says how big they are;
neither says whether the warehouse is getting better at billing. The rate is the measure of that: a
month that credited back two percent of what it billed is a month that mostly got it right, and a
month that credited back fifteen is a month the rate card and the work disagreed.

The month is the month the bill's period ended in, so the correction sits against the work it came
from. A credit against a bill that is no longer live is left out, for the same reason its money is.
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
class CreditMonth:
    """One month of billing and the money credited back against it."""

    month: str
    billed: Money
    credited: Money

    @property
    def share(self) -> int:
        """The credited part of the month's billing, in basis points."""
        if self.billed.cents == 0:
            return 0
        return (
            Money(self.credited.cents)
            .scaled(
                numerator=BASIS_POINTS, denominator=self.billed.cents, rounding=Rounding.HALF_UP
            )
            .cents
        )


def by_month(tx: Transaction) -> list[CreditMonth]:
    """Every month with a live bill, oldest month first."""
    months: dict[str, str] = {}
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        month = f"{invoice.period_end.year:04d}-{invoice.period_end.month:02d}"
        months[invoice.number] = month
        row = running.setdefault(month, [0, 0])
        row[0] += invoice.subtotal.cents
    for credit in credit_notes.credit_notes(tx, limit=MAX_ROWS):
        known = months.get(credit.invoice_number)
        if known is None:
            continue
        credited_row = running.setdefault(known, [0, 0])
        credited_row[1] += credit.amount.cents
    return [
        CreditMonth(month=month, billed=Money(counts[0]), credited=Money(counts[1]))
        for month, counts in sorted(running.items())
    ]
