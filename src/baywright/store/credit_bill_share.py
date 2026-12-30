"""What part of the bills were given a credit, and how many notes each one took.

A credit total says what was given back; it does not say how many bills needed giving back. A book
where one bill in fifty was credited is a book with an occasional mistake, and a book where one bill
in three was credited is a rate that is wrong everywhere and is being fixed one bill at a time. The
bills and the notes against them are both on the record, so the share is arithmetic over them.

A voided bill is left out of the count: it was billed and unsaid, so it was never a bill anybody
paid. The share is of the live bills, because a credit is a correction to a bill that stands.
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
class CreditBills:
    """The live bills, how many of them were credited, and what the notes came to."""

    bills: int
    credited: int
    notes: int
    given_back: Money

    @property
    def share_basis_points(self) -> int:
        """The credited bills as a part of the live bills."""
        if self.bills == 0:
            return 0
        return (
            Money(self.credited)
            .scaled(numerator=BASIS_POINTS, denominator=self.bills, rounding=Rounding.HALF_UP)
            .cents
        )


def summary(tx: Transaction) -> CreditBills:
    """The book's bills and the credits written against them."""
    live = {
        invoice.id
        for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
        if invoice.voided_at is None
    }
    credited: set[str] = set()
    notes = 0
    cents = 0
    for credit in credit_notes.credit_notes(tx, limit=MAX_ROWS):
        if credit.invoice_id not in live:
            continue
        credited.add(credit.invoice_id)
        notes += 1
        cents += credit.amount.cents
    return CreditBills(
        bills=len(live), credited=len(credited), notes=notes, given_back=Money(cents)
    )
