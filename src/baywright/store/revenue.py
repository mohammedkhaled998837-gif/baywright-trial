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
    held_money: Money = Money(0)
    adjustments: Money = Money(0)


def _month_of(moment: date) -> str:
    return f"{moment.year:04d}-{moment.month:02d}"


def monthly(
    tx: Transaction, *, since: date | None = None, customer: str | None = None
) -> list[MonthRevenue]:
    """Every month with an invoice in it, oldest first, optionally from a month."""
    running: dict[str, balance.Totals] = {}
    currency = ""
    for invoice in invoicing.list_invoices(tx):
        if customer is not None and invoice.customer_code != customer:
            continue
        if invoice.voided_at is not None:
            # A bill issued in error was never revenue, so it is not a month of it.
            continue
        service_start = invoice.period_start
        if since is not None and service_start < since:
            continue
        month = _month_of(service_start)
        running.setdefault(month, balance.Totals()).add(balance.amounts(tx, invoice))
        currency = currency or invoice.currency
    return [
        MonthRevenue(
            month=month,
            invoices=counts.invoices,
            currency=currency,
            invoiced=counts.invoiced,
            paid=counts.paid,
            credited=counts.credited,
            written_off=counts.written_off,
            adjustments=counts.adjustments,
            open=counts.open,
            held_money=counts.held_money,
        )
        for month, counts in sorted(running.items())
    ]
