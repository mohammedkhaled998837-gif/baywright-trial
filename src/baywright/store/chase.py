"""Debts nobody has asked about: open invoices with no recent reminder.

A reminder that was sent is a fact; the fact that matters on a Monday is the opposite -
which open bills nobody has chased, or nobody has chased lately. This reads the open
invoices, finds the last reminder against each, and keeps the ones where that was longer
ago than the operator's window (or never happened at all).

Disputed invoices are left out: the customer is on the phone, so a reminder is the wrong
move and the report would be telling somebody to send one. A bill with no reminder at all
is the most urgent, so it sorts first with its age standing in for the gap.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from baywright.clock import day_of, from_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.money import Money
from baywright.store import balance, invoicing, warehouse
from baywright.store.history import historical

# One page of invoices is what this reads; a bigger book wants a window, not a list.


@dataclass(frozen=True, slots=True)
class UnchasedInvoice:
    """One open bill nobody has asked about inside the window."""

    number: str
    customer: str
    currency: str
    open: Money
    days_open: int
    days_since_reminder: int | None


@historical
def unchased(tx: Transaction, *, as_of: date, within_days: int = 14) -> list[UnchasedInvoice]:
    """Every open, undisputed bill with no reminder inside the window, quietest first."""
    if within_days < 0:
        raise ConflictError("the window cannot be negative", within_days=within_days)
    offset = warehouse.offset_hours(tx)
    found: list[UnchasedInvoice] = []
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None or invoice.disputed_at is not None:
            continue
        owed = balance.outstanding_of(tx, invoice.id)
        if owed.cents <= 0:
            continue
        issued_on = day_of(from_text(invoice.issued_at), offset_hours=offset)
        row = tx.query_one(
            "SELECT MAX(sent_at) AS last_sent FROM invoice_reminder WHERE invoice_id = ?",
            (invoice.id,),
        )
        last_sent = (
            None
            if row is None or row["last_sent"] is None
            else day_of(from_text(str(row["last_sent"])), offset_hours=offset)
        )
        since = None if last_sent is None else max(0, (as_of - last_sent).days)
        if since is not None and since < within_days:
            continue
        found.append(
            UnchasedInvoice(
                number=invoice.number,
                customer=invoice.customer_code or "",
                currency=invoice.currency,
                open=owed,
                days_open=max(0, (as_of - issued_on).days),
                days_since_reminder=since,
            )
        )
    return sorted(
        found,
        key=lambda entry: (
            entry.days_since_reminder is not None,
            -(entry.days_since_reminder or 0),
            -entry.days_open,
        ),
    )
