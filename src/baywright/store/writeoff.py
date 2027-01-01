"""Writing off what will not be paid: the money that is not coming.

A credit is a charge that was wrong; a write-off is a charge that was right and will
not be collected. They are kept apart because a business reading its own numbers needs
the difference: a credit is a correction and says nothing about the customer, a
write-off is a loss and says the debt is finished.

What is written off is what is still open, never a part of it: a partial write-off is
a credit by another name, and letting the two overlap would mean an invoice could be
half loss and half correction with no way to tell which figure was which. So the
amount is not an argument - it is the balance - and an invoice that owes nothing is
refused rather than stored as a zero row.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from typing import Final

from baywright.clock import Clock, day_of, from_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.money import Money
from baywright.store import balance, invoicing, overdue, support, warehouse

WRITEOFF_PREFIX: Final[str] = "iwo"


@dataclass(frozen=True, slots=True)
class WriteOff:
    """One amount given up on, against one invoice, with the reason it was."""

    id: str
    invoice_id: str
    invoice_number: str
    amount: Money
    currency: str
    reason: str
    written_off_at: datetime


def _to_writeoff(row: sqlite3.Row) -> WriteOff:
    return WriteOff(
        id=str(row["id"]),
        invoice_id=str(row["invoice_id"]),
        invoice_number=str(row["number"]),
        amount=Money(int(row["amount_cents"])),
        currency=str(row["currency"]),
        reason=str(row["reason"]),
        written_off_at=from_text(str(row["written_off_at"])),
    )


def record_writeoff(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    reason: str,
    on: date | None = None,
) -> WriteOff:
    """Give up on what an invoice still owes, which is the whole open balance."""
    invoice = invoicing.require_live(tx, number, purpose="nothing can be written off it")
    if not reason.strip():
        raise ConflictError(
            "a write-off needs a reason: it is the record of why the money was given up",
            number=number,
        )
    offset = warehouse.offset_hours(tx)
    if on is not None and on < day_of(from_text(invoice.issued_at), offset_hours=offset):
        raise ConflictError(
            "a write-off cannot be dated before the invoice was issued",
            number=number,
            issued_on=day_of(from_text(invoice.issued_at), offset_hours=offset).isoformat(),
        )
    outstanding = balance.outstanding_of(tx, invoice.id)
    if outstanding.cents <= 0:
        raise ConflictError(
            "this invoice owes nothing to write off",
            number=number,
            outstanding=outstanding.format(),
            hint="record a credit note instead if a charge was wrong",
        )
    writeoff_id = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="invoice_writeoff",
        prefix=WRITEOFF_PREFIX,
        values={
            "invoice_id": invoice.id,
            "amount_cents": outstanding.cents,
            "currency": invoice.currency,
            "reason": reason.strip(),
            "written_off_at": support.stamp_on(
                clock, on, offset_hours=offset, field="written-off-on"
            ),
        },
        detail={
            "number": number,
            "amount": outstanding.format(),
            "reason": reason.strip(),
        },
    )
    row = tx.query_one(
        "SELECT writeoff.*, invoice.number AS number FROM invoice_writeoff writeoff "
        "JOIN invoice ON invoice.id = writeoff.invoice_id WHERE writeoff.id = ?",
        (writeoff_id,),
    )
    if row is None:  # pragma: no cover - the row was just written
        raise ConflictError("the write-off could not be read back", number=number)
    return _to_writeoff(row)


def _available(tx: Transaction, invoice_id: str, day: date) -> list[tuple[str, int]]:
    """Find how much can be restored without undoing a later recovery twice."""
    offset = warehouse.offset_hours(tx)
    rows = tx.query_all(
        """SELECT original_id,written_off_at,amount_cents FROM writeoff_entry
           WHERE invoice_id=? ORDER BY written_off_at, original_id""",
        (invoice_id,),
    )
    running: dict[str, int] = {}
    ceilings: dict[str, int] = {}
    for row in rows:
        loss = str(row["original_id"])
        previous = running.get(loss, 0)
        if day_of(from_text(row["written_off_at"]), offset_hours=offset) > day:
            ceilings[loss] = min(previous, ceilings.get(loss, previous))
        running[loss] = previous + int(row["amount_cents"])
    return [(loss, min(current, ceilings.get(loss, current))) for loss, current in running.items()]


def restore(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    invoice: invoicing.Invoice,
    amount: Money | None,
    reason: str,
    stamp: str,
    payment_id: str | None = None,
) -> Money:
    """Reopen the oldest remaining losses first. Recovery also posts a payment."""
    if not reason.strip():
        raise ConflictError("a write-off reversal needs a reason")
    if amount is not None and amount.cents <= 0:
        raise ConflictError("a write-off reversal must be more than zero")
    available = _available(tx, invoice.id, warehouse.calendar_day(tx, from_text(stamp)))
    ceiling = sum(cents for _, cents in available)
    if not ceiling:
        if balance.written_off_of(tx, invoice.id).cents:
            raise ConflictError("cannot reverse before the write-off is available")
        raise ConflictError("this bill has nothing left written off")
    if amount is None:
        amount = Money(ceiling)
    if amount.cents > ceiling:
        raise ConflictError(f"only {Money(ceiling).format()} remains written off for that day")
    left = amount.cents
    for loss, capacity in available:
        take = min(left, capacity)
        if take > 0:
            support.audited_insert(
                tx,
                ids=ids,
                clock=clock,
                actor=actor,
                table="debt_restoration",
                prefix="idr",
                values={
                    "writeoff_id": loss,
                    "payment_id": payment_id,
                    "amount_cents": take,
                    "occurred_at": stamp,
                    "reason": reason.strip(),
                },
                detail={
                    "number": invoice.number,
                    "writeoff": loss,
                    "payment": payment_id,
                    "amount": Money(take).format(),
                    "reason": reason.strip(),
                },
            )
            left -= take
    return amount


def reverse(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    amount: Money | None,
    reason: str,
    on: date | None = None,
) -> Money:
    invoice = invoicing.require_live(tx, number, purpose="cannot reverse a write-off")
    stamp = support.stamp_on(clock, on, field="on", offset_hours=warehouse.offset_hours(tx))
    return restore(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        invoice=invoice,
        amount=amount,
        reason=reason,
        stamp=stamp,
    )


def writeoffs(
    tx: Transaction, *, number: str | None = None, limit: int | None = None, history: bool = False
) -> list[WriteOff]:
    """Write-offs newest first, optionally for one invoice."""
    support.check_page_size(limit)
    rows = tx.query_page(
        """WITH entries AS (
             SELECT id,invoice_id,amount_cents,currency,reason,written_off_at
             FROM remaining_writeoff WHERE NOT ?1
             UNION ALL
             SELECT id,invoice_id,amount_cents,currency,reason,written_off_at
             FROM writeoff_entry WHERE ?1
           )
           SELECT e.*, i.number FROM entries e JOIN invoice i ON i.id=e.invoice_id
           WHERE (?2 IS NULL OR i.number=?2)
           ORDER BY e.written_off_at DESC,e.id LIMIT ?""",
        (history, number),
        limit=limit,
    )
    return [_to_writeoff(row) for row in rows]


def write_off_candidates(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    as_of: date,
    older_than_days: int,
    reason: str,
) -> list[WriteOff]:
    """Give up on every late bill that has had nothing paid against it, in one pass.

    This is the decision the candidates report puts in front of somebody, taken: each bill
    gets its own write-off row with the same reason, so the books say one thing per bill and
    an audit can still see which bills were given up together.
    """
    return [
        record_writeoff(
            tx, ids=ids, clock=clock, actor=actor, number=entry.number, reason=reason, on=as_of
        )
        for entry in overdue.write_off_candidates(tx, as_of=as_of, older_than_days=older_than_days)
    ]
