"""
Setting or clearing the note on a receipt.

The note on a receipt is where the thing the lines cannot say goes: "two pallets short",
"driver would not wait", "the seal was broken". It is written when the receipt is created
and could not be corrected, so what the receiver found at the door stayed in a message
instead of on the document the invoice is checked against.

The note is replaced whole, and an empty one clears it. Only a draft takes a new note: a
posted receipt has already changed the ledger, and its note explains what happened rather
than planning it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.clock import Clock, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.store import audit, receiving, support

MAX_ROWS: Final[int] = 500
MAX_NOTE: Final[int] = 500


@dataclass(frozen=True, slots=True)
class NoteChange:
    """One change to a receipt's note: the number, the old note and the new one."""

    number: str
    before: str
    after: str


def set_note(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    receipt_id: str,
    note: str | None,
) -> NoteChange:
    """Record a note on a draft receipt, or clear it when there is nothing to say."""
    current = receiving.require(tx, receipt_id)
    if current.posted_at is not None:
        raise ConflictError(
            "a posted receipt already changed the ledger",
            number=current.number,
        )
    cleaned = None if note is None or not note.strip() else note.strip()
    if cleaned is not None and len(cleaned) > MAX_NOTE:
        raise ConflictError("the note is too long", length=len(cleaned), limit=MAX_NOTE)
    support.set_column(
        tx,
        table="receipt",
        identifier=current.id,
        column="note",
        value=cleaned,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="receipt.note",
        entity="receipt",
        entity_id=current.id,
        detail={"number": current.number, "before": current.note or "", "after": cleaned or ""},
    )
    return NoteChange(number=current.number, before=current.note or "", after=cleaned or "")
