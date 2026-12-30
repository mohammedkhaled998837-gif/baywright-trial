"""Credit notes written against bills that were already voided.

Money given back on a bill that no longer exists is money given back twice: the bill was unsaid, so
nothing was owed on it, and the credit then took money off the book that was never on it. It is a
mistake that nets out in a total and hides in a list of credits, and it is worth finding before a
customer is told they are in credit.

Only credits against voided bills are listed, with the reason recorded on each. A credit against a
live bill is a correction and belongs on the credit pages.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import credit_notes, invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class VoidedCredit:
    """One credit written against a voided bill: which bill, why, and how much."""

    bill: str
    reason: str
    amount: Money


def credits_on_void(tx: Transaction) -> list[VoidedCredit]:
    """Every credit against a voided bill, the largest first."""
    voided = {
        invoice.id: invoice.number
        for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
        if invoice.voided_at is not None
    }
    found = [
        VoidedCredit(
            bill=voided[credit.invoice_id],
            reason=credit.reason.strip() or "no reason given",
            amount=credit.amount,
        )
        for credit in credit_notes.credit_notes(tx, limit=MAX_ROWS)
        if credit.invoice_id in voided
    ]
    return sorted(found, key=lambda row: (-row.amount.cents, row.bill))


def money(tx: Transaction) -> Money:
    """What all the credits against voided bills come to together."""
    return Money(sum(row.amount.cents for row in credits_on_void(tx)))
