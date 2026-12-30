"""How long customers take to pay: days from the bill to the last payment.

A balance says how much is owed; it does not say whether the customers are slow. Days
sales outstanding answers that: for every invoice that has been paid in full, the days
between the day it was issued and the day the last payment arrived, averaged - and split
by the month the bill went out, because a trend is what a manager acts on and a single
average over a year hides it.

Only closed invoices are measured. An invoice still open has no answer yet, and counting
it as "paid today" would flatter the number; counting it as overdue would invent one.
A credit or a write-off also closes an invoice, but not by payment, so those are left out
of the average and reported separately: how a debt ended is not how long it took to pay.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from baywright.clock import day_of, from_text
from baywright.db.connection import Transaction
from baywright.store import balance, invoicing, warehouse

# One page of invoices is what this reads; a warehouse with more bills wants a window.
MAX_INVOICES: int = 500


@dataclass(frozen=True, slots=True)
class MonthDso:
    """One month of billing: how fast the bills from it were paid."""

    month: str
    paid_in_full: int
    days: int
    worst_days: int


@dataclass(frozen=True, slots=True)
class DsoReport:
    """The whole picture: the average, the months behind it, and what was not paid."""

    paid_in_full: int
    average_days: int
    written_off: int
    credited: int
    months: list[MonthDso]


def _last_payment(tx: Transaction, invoice_id: str) -> date | None:
    """The day the last money against one invoice arrived, if any did."""
    row = tx.query_one(
        "SELECT MAX(paid_at) AS last_paid FROM invoice_payment WHERE invoice_id = ?",
        (invoice_id,),
    )
    if row is None or row["last_paid"] is None:
        return None
    return from_text(str(row["last_paid"])).date()


@dataclass(frozen=True, slots=True)
class CustomerDso:
    """How long one customer took to pay, over the bills that closed by payment."""

    customer: str
    paid_in_full: int
    days: int
    worst_days: int


def by_customer(tx: Transaction) -> list[CustomerDso]:
    """Days to payment per customer, the slowest first.

    Same rule as the whole-book report: only bills closed by money count, because a credit
    or a write-off closes a bill without anybody paying it.
    """
    offset = warehouse.offset_hours(tx)
    per_customer: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_INVOICES):
        if invoice.voided_at is not None:
            continue
        if balance.outstanding_of(tx, invoice.id).cents > 0:
            continue
        last_paid = _last_payment(tx, invoice.id)
        if last_paid is None:
            continue
        issued_on = day_of(from_text(invoice.issued_at), offset_hours=offset)
        per_customer.setdefault(invoice.customer_code or "", []).append(
            max(0, (last_paid - issued_on).days)
        )
    return sorted(
        [
            CustomerDso(
                customer=code,
                paid_in_full=len(days),
                days=sum(days) // len(days),
                worst_days=max(days),
            )
            for code, days in per_customer.items()
        ],
        key=lambda entry: (-entry.days, entry.customer),
    )


def report(tx: Transaction, *, customer: str | None = None) -> DsoReport:
    """Average days to payment, per month of billing, over the invoices on the books.

    ``customer`` measures one partner: whether a customer pays in a week or in a quarter
    is the fact that decides their terms, and it is invisible in an average over
    everybody.
    """
    offset = warehouse.offset_hours(tx)
    per_month: dict[str, list[int]] = {}
    paid_in_full = 0
    written_off = 0
    credited = 0
    for invoice in invoicing.list_invoices(tx, limit=MAX_INVOICES):
        if invoice.voided_at is not None:
            continue
        if customer is not None and invoice.customer_code != customer:
            continue
        open_now = balance.outstanding_of(tx, invoice.id)
        if open_now.cents > 0:
            continue
        last_paid = _last_payment(tx, invoice.id)
        if last_paid is None:
            # Closed without money: a credit note or a write-off, counted apart.
            if balance.written_off_of(tx, invoice.id).cents > 0:
                written_off += 1
            else:
                credited += 1
            continue
        issued_on = day_of(from_text(invoice.issued_at), offset_hours=offset)
        days = max(0, (last_paid - issued_on).days)
        month = f"{issued_on.year:04d}-{issued_on.month:02d}"
        per_month.setdefault(month, []).append(days)
        paid_in_full += 1
    months = [
        MonthDso(
            month=month,
            paid_in_full=len(days),
            days=sum(days) // len(days),
            worst_days=max(days),
        )
        for month, days in sorted(per_month.items())
    ]
    everything = [days for month_days in per_month.values() for days in month_days]
    return DsoReport(
        paid_in_full=paid_in_full,
        average_days=sum(everything) // len(everything) if everything else 0,
        written_off=written_off,
        credited=credited,
        months=months,
    )
