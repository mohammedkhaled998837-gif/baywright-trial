"""The receivables page: every number a Monday needs, added up once, in one place.

Each figure here already has an owner - the balance module says what is open, the overdue
module says what is late, the chase module says what nobody has asked about, the promises
module says what was promised - and this adds them up without deciding any of them again.
A dashboard that computed its own totals would be a second opinion about the same money,
and the second opinion is the one somebody quotes in a meeting.

Two rules worth stating. Open money counts every bill that still owes something, disputed
or not: a dispute is an argument about a charge, not a cancellation of it. And promised
money is counted from the promises that are still standing, not from the ones that were
broken, because a broken promise is already inside the overdue total and counting it twice
would make the page disagree with the reports it summarises.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date

from baywright.clock import day_of, from_text
from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.spec.enums import PartnerRole
from baywright.store import (
    balance,
    chase,
    forecast,
    invoicing,
    overdue,
    partners,
    promises,
    warehouse,
)
from baywright.store.history import historical


@dataclass(frozen=True, slots=True)
class Receivables:
    """The book at a glance, as of one day."""

    as_of: date
    open_invoices: int
    open_money: Money
    overdue_invoices: int
    overdue_money: Money
    disputed_invoices: int
    disputed_money: Money
    unchased_invoices: int
    unchased_money: Money
    promised_invoices: int
    promised_money: Money
    broken_promises: int
    broken_money: Money
    kept_promises: int
    write_off_candidates: int
    write_off_money: Money
    expected_weeks: int
    expected_money: Money
    held_money: Money = Money(0)
    fees: list[tuple[str, Money]] = field(default_factory=list)


def _fees_by_month(tx: Transaction) -> list[tuple[str, Money]]:
    """Charges added after issue, added up by the month they belong to."""
    rows = tx.query_all(
        "SELECT substr(charged_on, 1, 7) AS month, SUM(amount_cents) AS cents "
        "FROM invoice_fee WHERE invoice_id IN (SELECT id FROM invoice WHERE voided_at IS NULL) "
        "GROUP BY month ORDER BY month"
    )
    return [(str(row["month"]), Money(int(row["cents"]))) for row in rows]


@dataclass(frozen=True, slots=True)
class CustomerBook:
    """One customer's share of the open book."""

    customer: str
    name: str
    open_money: Money
    overdue_money: Money
    promised_money: Money
    broken_money: Money
    expected_money: Money = Money(0)
    held_money: Money = Money(0)


@historical
def one_customer(tx: Transaction, *, as_of: date, customer: str) -> CustomerBook | None:
    """One customer's line of the book, or nothing when they owe nothing."""
    for book in by_customer(tx, as_of=as_of):
        if book.customer == customer:
            return book
    return None


@dataclass(frozen=True, slots=True)
class OpenBill:
    """One open bill as a row of the book: what it is, what is left, and who promised what."""

    number: str
    customer: str
    name: str
    currency: str
    issued_on: date
    due_on: date | None
    total: Money
    paid: Money
    outstanding: Money
    days_late: int
    disputed: bool
    promised_on: date | None


@historical
def open_bills(tx: Transaction, *, as_of: date, limit: int | None = None) -> list[OpenBill]:
    """Every bill still holding money, the latest one first.

    This is the export a bookkeeper asks for: one row per bill, with what was issued, what
    was paid, what is left and how late it is, so the numbers can be added up outside the
    warehouse and still agree with the page they came from.
    """
    promised = promises.standing_dates(tx, as_of=as_of)
    found: list[OpenBill] = []
    for invoice in invoicing.list_invoices(tx, limit=limit):
        if invoice.voided_at is not None:
            continue
        owed = balance.outstanding_of(tx, invoice.id)
        if owed.cents == 0:
            continue
        due = None if invoice.due_on is None else date.fromisoformat(invoice.due_on)
        late = 0 if due is None else max(0, (as_of - due).days)
        found.append(
            OpenBill(
                number=invoice.number,
                customer=invoice.customer_code or "",
                name=invoice.customer_code or "",
                currency=invoice.currency,
                issued_on=day_of(
                    from_text(invoice.issued_at), offset_hours=warehouse.offset_hours(tx)
                ),
                due_on=due,
                total=invoice.total,
                paid=balance.paid_of(tx, invoice.id),
                outstanding=owed,
                days_late=late,
                disputed=invoice.disputed_at is not None,
                promised_on=promised.get(invoice.number),
            )
        )
    names = {
        partner.code: partner.name
        for partner in partners.list_partners(tx, role=PartnerRole.CUSTOMER)
    }
    named = [replace(row, name=names.get(row.customer, row.customer)) for row in found]
    return sorted(named, key=lambda row: (row.issued_on, row.number), reverse=True)


@historical
def by_customer(tx: Transaction, *, as_of: date, weeks: int = 4) -> list[CustomerBook]:
    """The open book split by customer, the biggest balance first.

    Same rules as the page above: every open bill counts, disputed or not, and a bill
    appears once in the promised column however many instalments it was split into.
    """
    open_by: dict[str, list[Money]] = {}
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None:
            continue
        owed = balance.outstanding_of(tx, invoice.id)
        if owed.cents == 0:
            continue
        open_by.setdefault(invoice.customer_code or "", []).append(owed)
    late_by: dict[str, list[Money]] = {}
    for entry in overdue.overdue(tx, as_of=as_of):
        late_by.setdefault(entry.customer, []).append(entry.open)
    promised_by: dict[str, dict[str, int]] = {}
    broken_by: dict[str, dict[str, int]] = {}
    for status in promises.promises(tx, as_of=as_of):
        target = broken_by if status.broken else promised_by
        if status.kept:
            continue
        bucket = target.setdefault(status.promise.customer, {})
        bucket.setdefault(status.promise.invoice_number, status.open)
    expected_by: dict[str, int] = {
        entry.customer: entry.due.cents
        for entry in forecast.by_customer(tx, as_of=as_of, weeks=weeks)
    }
    books: list[CustomerBook] = []
    for code, amounts in open_by.items():
        found = None if code == "" else partners.find_by_code(tx, code)
        books.append(
            CustomerBook(
                customer=code,
                name=code if found is None else found.name,
                open_money=sum_money(amounts),
                held_money=Money(sum(max(0, -a.cents) for a in amounts)),
                overdue_money=sum_money(late_by.get(code, [])),
                promised_money=sum_money(
                    [Money(cents) for cents in promised_by.get(code, {}).values()]
                ),
                broken_money=sum_money(
                    [Money(cents) for cents in broken_by.get(code, {}).values()]
                ),
                expected_money=Money(expected_by.get(code, 0)),
            )
        )
    return sorted(books, key=lambda book: (-book.open_money.cents, book.customer))


@historical
def report(tx: Transaction, *, as_of: date, within_days: int = 14, weeks: int = 4) -> Receivables:
    """Add up the open book, its lateness, the chase and the promises standing on it."""
    open_money: list[Money] = []
    open_count = 0
    disputed_money: list[Money] = []
    disputed_count = 0
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None:
            continue
        owed = balance.outstanding_of(tx, invoice.id)
        if owed.cents == 0:
            continue
        open_count += int(owed.cents > 0)
        open_money.append(owed)
        if invoice.disputed_at is not None and owed.cents > 0:
            disputed_count += 1
            disputed_money.append(owed)
    late = overdue.overdue(tx, as_of=as_of)
    quiet = chase.unchased(tx, as_of=as_of, within_days=within_days)
    judged = promises.promises(tx, as_of=as_of)
    standing = [status for status in judged if not status.broken and not status.kept]
    broken = [status for status in judged if status.broken]
    candidates = overdue.write_off_candidates(tx, as_of=as_of)
    # One line per bill, not per promise: a plan has several instalments against the
    # same balance, and adding the balance once for each would inflate the page.
    first_standing: dict[str, int] = {}
    for status in standing:
        first_standing.setdefault(status.promise.invoice_number, status.open)
    first_broken: dict[str, int] = {}
    for status in broken:
        first_broken.setdefault(status.promise.invoice_number, status.open)
    return Receivables(
        as_of=as_of,
        open_invoices=open_count,
        open_money=sum_money(open_money),
        held_money=Money(sum(max(0, -a.cents) for a in open_money)),
        overdue_invoices=len(late),
        overdue_money=sum_money([entry.open for entry in late]),
        disputed_invoices=disputed_count,
        disputed_money=sum_money(disputed_money),
        unchased_invoices=len(quiet),
        unchased_money=sum_money([entry.open for entry in quiet]),
        promised_invoices=len(first_standing),
        promised_money=sum_money([Money(cents) for cents in first_standing.values()]),
        broken_promises=len(broken),
        broken_money=sum_money([Money(cents) for cents in first_broken.values()]),
        kept_promises=sum(1 for status in judged if status.kept),
        write_off_candidates=len(candidates),
        write_off_money=sum_money([entry.open for entry in candidates]),
        expected_weeks=weeks,
        expected_money=sum_money(
            [entry.due for entry in forecast.by_customer(tx, as_of=as_of, weeks=weeks)]
        ),
        fees=_fees_by_month(tx),
    )
