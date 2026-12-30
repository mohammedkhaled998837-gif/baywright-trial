"""
How long each customer has gone without a credit note, against the newest note in the book.

A credit is a cost and a quiet customer is a cheap customer, so this page is read the other way
round from the last-bill page: a customer who has not been credited in months is a customer
whose bills are right, and a customer credited every month is a rate or a process that keeps
being wrong. Measuring against the newest note in the book keeps the answer fixed, so the page
cannot read differently because it was opened on a different day.

A customer with no credit at all is listed at the full distance from the newest note, because
the question is how long they have gone without one and for them it is the whole book.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.store import credit_notes, invoicing, warehouse

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CreditSilence:
    """One customer: the last day they were credited, and how far behind the newest note that is."""

    customer: str
    last_credited: date | None
    days_behind: int


def by_customer(tx: Transaction) -> list[CreditSilence]:
    """Each customer with a bill, the one credited most recently first."""
    offset = warehouse.offset_hours(tx)
    owners: dict[str, str] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        customer = invoice.customer_code or invoice.customer_id or "unknown"
        owners[invoice.id] = customer
    newest: date | None = None
    last: dict[str, date] = {}
    for credit in credit_notes.credit_notes(tx, limit=MAX_ROWS):
        credited = day_of(credit.credited_at, offset_hours=offset)
        if newest is None or credited > newest:
            newest = credited
        if credit.invoice_id not in owners:
            continue
        customer = owners[credit.invoice_id]
        if customer not in last or credited > last[customer]:
            last[customer] = credited
    if not owners:
        return []
    reference = newest
    found: list[CreditSilence] = []
    for customer in set(owners.values()):
        day = last.get(customer)
        behind = 0 if (day is None or reference is None) else (reference - day).days
        found.append(CreditSilence(customer=customer, last_credited=day, days_behind=behind))
    return sorted(found, key=lambda row: (row.days_behind, row.customer))
