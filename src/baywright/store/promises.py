"""The days customers said the money would arrive, and whether it did.

A promise is a fact about a conversation: on this day somebody said the transfer would go
out. It is kept beside the invoice, never on it, because a customer who moves the date
twice leaves a trail and the invoice stays exactly as issued.

Whether a promise was kept is worked out here rather than stored. A stored verdict goes
stale the moment money arrives late, and a report that says "kept" about a bill paid a
month after the date would be worse than no report. So a promise is kept when the invoice
was paid in full on or before the day promised, broken when that day has passed and money
is still owed, and pending while the day has not come yet.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import Clock, from_text, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.store import balance, invoicing, support, warehouse

PROMISE_PREFIX: Final[str] = "ivp"


@dataclass(frozen=True, slots=True)
class Promise:
    """One date a customer gave for one invoice."""

    id: str
    invoice_id: str
    invoice_number: str
    customer: str
    promised_on: date
    noted_at: str
    note: str | None


@dataclass(frozen=True, slots=True)
class PromiseStatus:
    """One promise judged against what the books show now."""

    promise: Promise
    open: int
    kept: bool
    broken: bool
    days_late: int | None


def _to_promise(row: sqlite3.Row) -> Promise:
    return Promise(
        id=str(row["id"]),
        invoice_id=str(row["invoice_id"]),
        invoice_number=str(row["number"]),
        customer=support.text_or_none(row["customer_code"]) or "",
        promised_on=date.fromisoformat(str(row["promised_on"])),
        noted_at=str(row["noted_at"]),
        note=support.text_or_none(row["note"]),
    )


def record(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    promised_on: date,
    note: str | None = None,
) -> Promise:
    """Record the day a customer said this invoice would be paid.

    A promise is refused on a bill that owes nothing, and on one that is void: there is
    no money to promise. A promise before the day the bill was issued is refused too,
    because nobody can promise money against a charge that did not exist yet.
    """
    invoice = invoicing.require_by_number(tx, number)
    if invoice.voided_at is not None:
        raise ConflictError("this invoice is void: there is nothing to promise", number=number)
    if balance.outstanding_of(tx, invoice.id).cents <= 0:
        raise ConflictError("this invoice owes nothing: there is nothing to promise", number=number)
    issued_on = from_text(invoice.issued_at).date()
    if promised_on < issued_on:
        raise ConflictError(
            "a promise cannot come before the bill was issued",
            number=number,
            promised_on=promised_on.isoformat(),
            issued_on=issued_on.isoformat(),
        )
    promise_id = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="invoice_promise",
        prefix=PROMISE_PREFIX,
        values={
            "invoice_id": invoice.id,
            "promised_on": promised_on.isoformat(),
            "noted_at": to_text(clock.now()),
            "note": None if note is None else note.strip() or None,
        },
        detail={"number": number, "promised_on": promised_on.isoformat()},
    )
    row = tx.query_one(
        "SELECT promise.*, invoice.number AS number, partner.code AS customer_code "
        "FROM invoice_promise promise JOIN invoice ON invoice.id = promise.invoice_id "
        "LEFT JOIN partner ON partner.id = invoice.customer_id "
        "WHERE promise.id = ?",
        (promise_id,),
    )
    if row is None:  # pragma: no cover - the row was just written
        raise ConflictError("the promise could not be read back", number=number)
    return _to_promise(row)


def _paid_by(tx: Transaction, invoice_id: str, day: date) -> bool:
    """Whether the money for this invoice was all in by the end of that day."""
    row = tx.query_one(
        "SELECT MAX(date(paid_at, ?)) AS last_paid FROM invoice_payment WHERE invoice_id = ?",
        (f"{warehouse.offset_hours(tx):+d} hours", invoice_id),
    )
    if row is None or row["last_paid"] is None:
        return False
    return str(row["last_paid"]) <= day.isoformat()


def judge(tx: Transaction, *, promise: Promise, as_of: date) -> PromiseStatus:
    """Judge one promise against the payments on its invoice."""
    owed = balance.outstanding_of(tx, promise.invoice_id)
    paid_by = _paid_by(tx, promise.invoice_id, promise.promised_on)
    kept = paid_by and owed.cents <= 0
    broken = not kept and promise.promised_on < as_of
    late = None if not broken else (as_of - promise.promised_on).days
    return PromiseStatus(
        promise=promise,
        open=owed.cents,
        kept=kept,
        broken=broken,
        days_late=late,
    )


def record_of(tx: Transaction, *, as_of: date, customer: str) -> PromiseRecord | None:
    """One customer's promise record, or nothing when they never gave a date."""
    for record in reliability(tx, as_of=as_of, customer=customer):
        return record
    return None


def standing_by_invoice(
    tx: Transaction, *, as_of: date, limit: int | None = None
) -> dict[str, int]:
    """Open cents per invoice that carries a promise still standing, one entry per bill.

    A plan gives one bill several promises; the balance behind it is counted once, because
    the money owed is one number however many dates it was split across.
    """
    standing: dict[str, int] = {}
    for status in promises(tx, as_of=as_of, limit=limit):
        if status.kept or status.broken:
            continue
        standing.setdefault(status.promise.invoice_number, status.open)
    return standing


def standing_dates(tx: Transaction, *, as_of: date, limit: int | None = None) -> dict[str, date]:
    """The latest date still standing per invoice, for a page that shows it in one row.

    A customer who moves the date twice leaves a trail, and the row that matters is the one
    they last said - so the newest promise that has not been settled is the date shown.
    """
    dates: dict[str, date] = {}
    for status in promises(tx, as_of=as_of, limit=limit):
        if status.kept or status.broken:
            continue
        current = dates.get(status.promise.invoice_number)
        if current is None or status.promise.promised_on > current:
            dates[status.promise.invoice_number] = status.promise.promised_on
    return dates


@dataclass(frozen=True, slots=True)
class PromiseRecord:
    """How one customer's promises went: kept, broken, and still standing."""

    customer: str
    kept: int
    broken: int
    standing: int
    broken_money: Money
    standing_money: Money


@dataclass(frozen=True, slots=True)
class PromiseMonth:
    """One month of promises: how many were made, kept, broken, and what they were worth."""

    month: str
    made: int
    kept: int
    broken: int
    standing: int
    broken_money: Money


def by_month(tx: Transaction, *, as_of: date, limit: int | None = None) -> list[PromiseMonth]:
    """Promises grouped by the month they were made for, oldest first.

    The customer view says who keeps their word; this says when the book is promised to
    arrive, which is the shape of the next few weeks of cash. A month with three broken
    promises and no kept ones is the month somebody has to be told about now, not after it
    has passed.
    """
    months: dict[str, dict[str, int]] = {}
    for status in promises(tx, as_of=as_of, limit=limit):
        day = status.promise.promised_on
        month = f"{day.year:04d}-{day.month:02d}"
        bucket = months.setdefault(
            month, {"made": 0, "kept": 0, "broken": 0, "standing": 0, "broken_money": 0}
        )
        bucket["made"] += 1
        if status.kept:
            bucket["kept"] += 1
        elif status.broken:
            bucket["broken"] += 1
            bucket["broken_money"] += status.open
        else:
            bucket["standing"] += 1
    return [
        PromiseMonth(
            month=month,
            made=counts["made"],
            kept=counts["kept"],
            broken=counts["broken"],
            standing=counts["standing"],
            broken_money=Money(counts["broken_money"]),
        )
        for month, counts in sorted(months.items())
    ]


def reliability(
    tx: Transaction, *, as_of: date, customer: str | None = None, limit: int | None = None
) -> list[PromiseRecord]:
    """Every customer who gave a promise, the ones who missed the most first.

    A customer who promises often and misses often is a different problem from one who
    promises once and pays: the counts say which, and the money behind the broken promises
    says how much the difference is worth.
    """
    judged = promises(tx, as_of=as_of, customer=customer, limit=limit)
    totals: dict[str, dict[str, int]] = {}
    for status in judged:
        code = status.promise.customer
        bucket = totals.setdefault(
            code, {"kept": 0, "broken": 0, "standing": 0, "broken_money": 0, "standing_money": 0}
        )
        if status.kept:
            bucket["kept"] += 1
        elif status.broken:
            bucket["broken"] += 1
            bucket["broken_money"] += status.open
        else:
            bucket["standing"] += 1
            bucket["standing_money"] += status.open
    return sorted(
        [
            PromiseRecord(
                customer=code,
                kept=counts["kept"],
                broken=counts["broken"],
                standing=counts["standing"],
                broken_money=Money(counts["broken_money"]),
                standing_money=Money(counts["standing_money"]),
            )
            for code, counts in totals.items()
        ],
        key=lambda record: (-record.broken, -record.broken_money.cents, record.customer),
    )


def promises(
    tx: Transaction,
    *,
    as_of: date,
    number: str | None = None,
    customer: str | None = None,
    limit: int | None = None,
) -> list[PromiseStatus]:
    """Every promise on the book, judged, the broken ones first."""
    support.check_page_size(limit)
    rows = tx.query_page(
        "SELECT promise.*, invoice.number AS number, partner.code AS customer_code "
        "FROM invoice_promise promise JOIN invoice ON invoice.id = promise.invoice_id "
        "LEFT JOIN partner ON partner.id = invoice.customer_id "
        "WHERE (? IS NULL OR invoice.number = ?) AND (? IS NULL OR partner.code = ?) "
        "ORDER BY promise.promised_on, promise.id LIMIT ?",
        (
            number,
            number,
            customer,
            customer,
        ),
        limit=limit,
    )
    judged = [judge(tx, promise=_to_promise(row), as_of=as_of) for row in rows]
    return sorted(
        judged,
        key=lambda status: (
            not status.broken,
            status.promise.promised_on,
            status.promise.invoice_number,
        ),
    )
