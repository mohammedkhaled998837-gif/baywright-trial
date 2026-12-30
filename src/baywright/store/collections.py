"""What chasing a debt actually achieved: did the reminder make the money arrive?

A reminder log says how often the business asked. It does not say whether asking worked,
and a business that sends four letters before every payment is spending its own time to
collect money it would have had anyway. So this measures the invoices that were paid in
full and reports, for each of them, how many reminders went out before the money arrived
and how many days passed between the first reminder and the last payment.

Only invoices closed by money are measured. A bill closed by a credit note or a write-off
has no payment date, and counting it as "paid the day the reminder went out" would make
chasing look better than it is. Days are measured from the first reminder, not from the
issue date: the question is what the reminder did, not how old the bill is.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of, from_text
from baywright.db.connection import Transaction
from baywright.store import balance, invoicing, warehouse

# One page of invoices is what this reads; a bigger book wants a window.
MAX_INVOICES: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ChasedInvoice:
    """One bill that was paid in full after somebody asked for the money."""

    number: str
    customer: str
    reminders: int
    days_to_pay: int


@dataclass(frozen=True, slots=True)
class CollectionsReport:
    """How the chase went, over every bill on the books."""

    paid_in_full: int
    reminded: int
    paid_without_a_reminder: int
    average_days_after_first: int
    fastest: int | None
    slowest: int | None
    chased: list[ChasedInvoice]


def _last_payment(tx: Transaction, invoice_id: str, *, offset: int) -> date | None:
    """The warehouse day the last money against one invoice arrived, if any did."""
    row = tx.query_one(
        "SELECT MAX(paid_at) AS last_paid FROM invoice_payment WHERE invoice_id = ?",
        (invoice_id,),
    )
    if row is None or row["last_paid"] is None:
        return None
    return day_of(from_text(str(row["last_paid"])), offset_hours=offset)


def _chase(
    tx: Transaction, invoice_id: str, paid_on: date, *, offset: int
) -> tuple[int, date | None]:
    """How many reminders went out before the money arrived, and when the first did."""
    modifier = f"{offset:+d} hours"
    row = tx.query_one(
        "SELECT COUNT(*) AS sent, MIN(date(sent_at, ?)) AS first_day "
        "FROM invoice_reminder WHERE invoice_id = ? AND date(sent_at, ?) <= ?",
        (modifier, invoice_id, modifier, paid_on.isoformat()),
    )
    if row is None or int(row["sent"]) == 0 or row["first_day"] is None:
        return 0, None
    return int(row["sent"]), date.fromisoformat(str(row["first_day"]))


@dataclass(frozen=True, slots=True)
class CustomerChase:
    """How the chase went with one customer."""

    customer: str
    chased: int
    reminders: int
    average_days: int
    worst_days: int


def by_customer(
    tx: Transaction, *, customer: str | None = None, since: date | None = None
) -> list[CustomerChase]:
    """The chase per customer, the one that takes longest after the first letter first."""
    found = report(tx, customer=customer, since=since)
    totals: dict[str, list[ChasedInvoice]] = {}
    for entry in found.chased:
        totals.setdefault(entry.customer, []).append(entry)
    return sorted(
        [
            CustomerChase(
                customer=code,
                chased=len(entries),
                reminders=sum(entry.reminders for entry in entries),
                average_days=sum(entry.days_to_pay for entry in entries) // len(entries),
                worst_days=max(entry.days_to_pay for entry in entries),
            )
            for code, entries in totals.items()
        ],
        key=lambda entry: (-entry.average_days, -entry.chased, entry.customer),
    )


def report(
    tx: Transaction, *, customer: str | None = None, since: date | None = None
) -> CollectionsReport:
    """How many reminders it took, and how long after the first one the money arrived.

    ``customer`` measures one partner: a customer who pays on the second letter and one
    who pays on the fifth are two different problems, and the average over everybody
    hides both. ``since`` bounds the bills by the day they were issued, which is how a
    period is compared with the one before it.
    """
    offset = warehouse.offset_hours(tx)
    paid_in_full = 0
    chased: list[ChasedInvoice] = []
    for invoice in invoicing.list_invoices(tx, limit=MAX_INVOICES):
        if invoice.voided_at is not None:
            continue
        if customer is not None and invoice.customer_code != customer:
            continue
        if since is not None and day_of(from_text(invoice.issued_at), offset_hours=offset) < since:
            continue
        if balance.outstanding_of(tx, invoice.id).cents > 0:
            continue
        paid_on = _last_payment(tx, invoice.id, offset=offset)
        if paid_on is None:
            continue
        paid_in_full += 1
        sent, first_day = _chase(tx, invoice.id, paid_on, offset=offset)
        if sent == 0 or first_day is None:
            continue
        chased.append(
            ChasedInvoice(
                number=invoice.number,
                customer=invoice.customer_code or "",
                reminders=sent,
                days_to_pay=max(0, (paid_on - first_day).days),
            )
        )
    days = [entry.days_to_pay for entry in chased]
    return CollectionsReport(
        paid_in_full=paid_in_full,
        reminded=len(chased),
        paid_without_a_reminder=paid_in_full - len(chased),
        average_days_after_first=sum(days) // len(days) if days else 0,
        fastest=min(days) if days else None,
        slowest=max(days) if days else None,
        chased=sorted(chased, key=lambda entry: (-entry.days_to_pay, entry.number)),
    )
