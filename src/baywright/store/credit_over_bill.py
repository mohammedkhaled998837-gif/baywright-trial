"""
Bills that were credited back for more than they charged.

A credit larger than the bill it came off means the warehouse gave back money it never took on
that bill, and the difference lands on another bill or nowhere at all. It happens when a credit
is entered with an extra digit, when a credit belongs to a different bill, or when a bill was
corrected twice.

Only live bills are listed: a voided bill is unsaid, so the credits against it are a different
question. The excess is what was credited beyond the subtotal, and it is the amount to look at
first.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import credit_notes, invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class OverCredited:
    """One bill credited beyond its subtotal: who it belongs to and by how much."""

    customer: str
    bill: str
    subtotal: Money
    credited: Money

    @property
    def excess(self) -> Money:
        """What was credited beyond what the bill charged."""
        return Money(self.credited.cents - self.subtotal.cents)


def bills(tx: Transaction) -> list[OverCredited]:
    """Every live bill credited beyond its subtotal, the largest excess first."""
    owners: dict[str, tuple[str, str, int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        customer = invoice.customer_code or invoice.customer_id or "unknown"
        owners[invoice.id] = (customer, invoice.number, invoice.subtotal.cents)
    credited: dict[str, int] = {}
    for credit in credit_notes.credit_notes(tx, limit=MAX_ROWS):
        if credit.invoice_id not in owners:
            continue
        credited[credit.invoice_id] = credited.get(credit.invoice_id, 0) + credit.amount.cents
    found = [
        OverCredited(
            customer=owners[invoice_id][0],
            bill=owners[invoice_id][1],
            subtotal=Money(owners[invoice_id][2]),
            credited=Money(cents),
        )
        for invoice_id, cents in credited.items()
        if cents > owners[invoice_id][2]
    ]
    return sorted(found, key=lambda row: (-row.excess.cents, row.bill))
