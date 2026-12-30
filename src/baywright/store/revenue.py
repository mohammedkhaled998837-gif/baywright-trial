"""What was billed in each month, and how much of it has come in since.

A revenue report answers one question a total cannot: of what we billed in March, how
much has actually arrived. So the months are the months of the invoice, not the months
of the money - a payment in June against a March invoice belongs to March, because the
question is about the bill - and each row says how much was invoiced, paid, credited,
written off and still open.

Every figure comes from ``store/balance.py``, which owns the balance: a report that
added up its own columns would keep counting money that a credit or a write-off had
already taken off, and the row would not add up to the invoice it describes.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from baywright.clock import from_text
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import balance, invoicing


@dataclass(frozen=True, slots=True)
class MonthRevenue:
    """One month of billing, with what has come in against it so far."""

    month: str
    invoices: int
    currency: str
    invoiced: Money
    paid: Money
    credited: Money
    written_off: Money
    open: Money


def _month_of(moment: date) -> str:
    return f"{moment.year:04d}-{moment.month:02d}"


def monthly(
    tx: Transaction, *, since: date | None = None, customer: str | None = None
) -> list[MonthRevenue]:
    """Every month with an invoice in it, oldest first, optionally from a month."""
    running: dict[str, list[int]] = {}
    currency = ""
    for invoice in invoicing.list_invoices(tx):
        if customer is not None and invoice.customer_code != customer:
            continue
        if invoice.voided_at is not None:
            # A bill issued in error was never revenue, so it is not a month of it.
            continue
        issued_on = from_text(invoice.issued_at).date()
        if since is not None and issued_on < since:
            continue
        month = _month_of(issued_on)
        row = running.setdefault(month, [0, 0, 0, 0, 0, 0])
        row[0] += 1
        row[1] += invoice.total.cents
        row[2] += balance.paid_of(tx, invoice.id).cents
        row[3] += balance.credited_of(tx, invoice.id).cents
        row[4] += balance.written_off_of(tx, invoice.id).cents
        row[5] += balance.outstanding_of(tx, invoice.id).cents
        currency = currency or invoice.currency
    return [
        MonthRevenue(
            month=month,
            invoices=counts[0],
            currency=currency,
            invoiced=Money(counts[1]),
            paid=Money(counts[2]),
            credited=Money(counts[3]),
            written_off=Money(counts[4]),
            open=Money(counts[5]),
        )
        for month, counts in sorted(running.items())
    ]
