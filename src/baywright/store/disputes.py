"""Bills the customer is arguing about: how long the argument has run, and what it holds.

A dispute is not a write-off and not a payment. The money is still owed, the customer says
it should not be, and until somebody settles it the bill sits there. What a manager needs
from the list is the age: a dispute opened this morning is a conversation, one open for two
months is money that has quietly stopped moving, and the second kind is what this sorts
first.

The age is measured from the day the dispute was raised, not from the issue date, because
the question is how long the answer has taken. A bill that is disputed and already fully
paid is left out: there is nothing being held, so there is nothing to settle.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of, from_text
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import balance, invoicing, warehouse

MAX_INVOICES: Final[int] = 500


@dataclass(frozen=True, slots=True)
class DisputedInvoice:
    """One open argument, with how long it has run and what it holds."""

    number: str
    customer: str
    currency: str
    raised_on: date
    days_open: int
    open: Money
    reason: str


def disputes(
    tx: Transaction, *, as_of: date, customer: str | None = None, older_than: int | None = None
) -> list[DisputedInvoice]:
    """Every bill under dispute that still holds money, the longest argument first."""
    offset = warehouse.offset_hours(tx)
    found: list[DisputedInvoice] = []
    for invoice in invoicing.list_invoices(tx, limit=MAX_INVOICES):
        if invoice.voided_at is not None or invoice.disputed_at is None:
            continue
        if customer is not None and invoice.customer_code != customer:
            continue
        owed = balance.outstanding_of(tx, invoice.id)
        if owed.cents <= 0:
            continue
        raised = day_of(from_text(invoice.disputed_at), offset_hours=offset)
        found.append(
            DisputedInvoice(
                number=invoice.number,
                customer=invoice.customer_code or "",
                currency=invoice.currency,
                raised_on=raised,
                days_open=max(0, (as_of - raised).days),
                open=owed,
                reason=invoice.dispute_reason or "",
            )
        )
    if older_than is not None:
        found = [entry for entry in found if entry.days_open >= older_than]
    return sorted(found, key=lambda entry: (-entry.days_open, entry.number))
