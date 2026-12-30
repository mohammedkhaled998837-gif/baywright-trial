"""Reminders sent about an invoice: who was asked, when, and what was said.

Chasing a debt is a series of small events, and a business that cannot say when it last
asked for its money either asks too often or not at all. Each reminder is its own dated
row with a note, beside the invoice rather than on it, because the invoice is issued once
and never edited and a reminder is something that happened afterwards.

A reminder is refused on an invoice that owes nothing: there is nothing to ask for, and a
row saying otherwise would make the chase look busier than it is. A void bill is refused
for the same reason.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.clock import Clock, from_text, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.store import balance, invoicing, support

REMINDER_PREFIX: Final[str] = "ivr"


@dataclass(frozen=True, slots=True)
class Reminder:
    """One reminder sent about one invoice."""

    id: str
    invoice_id: str
    invoice_number: str
    sent_at: datetime
    note: str | None


def _to_reminder(row: sqlite3.Row) -> Reminder:
    return Reminder(
        id=str(row["id"]),
        invoice_id=str(row["invoice_id"]),
        invoice_number=str(row["number"]),
        sent_at=from_text(str(row["sent_at"])),
        note=None if row["note"] is None else str(row["note"]),
    )


def remind(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    note: str | None = None,
) -> Reminder:
    """Record that a reminder went out about this invoice."""
    invoice = invoicing.require_by_number(tx, number)
    if invoice.voided_at is not None:
        raise ConflictError("this invoice is void: there is nothing to ask for", number=number)
    if balance.outstanding_of(tx, invoice.id).cents <= 0:
        raise ConflictError("this invoice owes nothing: there is nothing to ask for", number=number)
    reminder_id = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="invoice_reminder",
        prefix=REMINDER_PREFIX,
        values={
            "invoice_id": invoice.id,
            "sent_at": to_text(clock.now()),
            "note": None if note is None else note.strip() or None,
        },
        detail={"number": number, "note": None if note is None else note.strip()},
    )
    row = tx.query_one(
        "SELECT reminder.*, invoice.number AS number FROM invoice_reminder reminder "
        "JOIN invoice ON invoice.id = reminder.invoice_id WHERE reminder.id = ?",
        (reminder_id,),
    )
    if row is None:  # pragma: no cover - the row was just written
        raise ConflictError("the reminder could not be read back", number=number)
    return _to_reminder(row)


def reminders(
    tx: Transaction, *, number: str | None = None, limit: int | None = None
) -> list[Reminder]:
    """Reminders newest first, optionally for one invoice."""
    support.check_page_size(limit)
    rows = tx.query_page(
        "SELECT reminder.*, invoice.number AS number FROM invoice_reminder reminder "
        "JOIN invoice ON invoice.id = reminder.invoice_id "
        "WHERE (? IS NULL OR invoice.number = ?) "
        "ORDER BY reminder.sent_at DESC, reminder.id LIMIT ?",
        (
            number,
            number,
        ),
        limit=limit,
    )
    return [_to_reminder(row) for row in rows]
