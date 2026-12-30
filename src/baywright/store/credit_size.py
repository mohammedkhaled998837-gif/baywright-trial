"""How big the corrections are: the average credit note per customer.

A credit-mix page says why the notes were given and a credit-lag page says how long they took to
arrive; neither says whether the warehouse is giving back small change or large amounts. One
customer corrected by two pounds a month and one corrected by two hundred once are both "one
credit note" on a count, and the second is the one that says the bill was wrong in a way that
mattered.

The average is per note rather than per bill, because a customer with many bills and one note is
being corrected rarely and a customer with one bill and many notes is being corrected constantly;
the note is the unit the warehouse pays out in. A credit against a bill that is no longer live is
left out, for the same reason its money is.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import credit_notes, invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CreditSize:
    """One customer's credit notes and what an average one is worth."""

    customer: str
    notes: int
    amount: Money

    @property
    def average(self) -> Money:
        """What one credit note is worth on average."""
        if self.notes == 0:
            return Money(0)
        return Money(self.amount.cents).scaled(
            numerator=1, denominator=self.notes, rounding=Rounding.HALF_UP
        )


def _live(tx: Transaction) -> dict[str, str]:
    """Each live bill's number against its customer."""
    return {
        invoice.number: invoice.customer_code or ""
        for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
        if invoice.voided_at is None
    }


def by_customer(tx: Transaction) -> list[CreditSize]:
    """Every customer with a credit note on a live bill, the largest average first."""
    live = _live(tx)
    running: dict[str, list[int]] = {}
    for credit in credit_notes.credit_notes(tx, limit=MAX_ROWS):
        customer = live.get(credit.invoice_number)
        if customer is None:
            continue
        row = running.setdefault(customer, [0, 0])
        row[0] += 1
        row[1] += credit.amount.cents
    found = [
        CreditSize(customer=customer, notes=counts[0], amount=Money(counts[1]))
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.average.cents, row.customer))
