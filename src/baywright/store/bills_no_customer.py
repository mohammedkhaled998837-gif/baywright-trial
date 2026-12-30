"""
Live bills that belong to no customer.

A bill with no customer is a bill nobody can be asked to pay. It is not a zero bill and it is
not a void one: the money is on the book and there is no partner to chase, which is why it is
worth its own list. It happens when a partner record is deleted, when a bill is imported without
its customer, or when a customer was never added.

Only live bills are listed. A voided bill with no customer has already been unsaid, and a bill
with a customer is somebody else's page.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class OrphanBill:
    """One live bill with no customer: its number, its period and what it carries."""

    number: str
    period: str
    total: Money


def bills(tx: Transaction) -> list[OrphanBill]:
    """Every live bill with no customer, the one carrying most money first."""
    found = [
        OrphanBill(
            number=invoice.number,
            period=f"{invoice.period_start.isoformat()}..{invoice.period_end.isoformat()}",
            total=invoice.total,
        )
        for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
        if invoice.voided_at is None and not (invoice.customer_code or invoice.customer_id)
    ]
    return sorted(found, key=lambda bill: (-bill.total.cents, bill.number))


def money(tx: Transaction) -> Money:
    """What all the bills with no customer come to together."""
    return Money(sum(bill.total.cents for bill in bills(tx)))
