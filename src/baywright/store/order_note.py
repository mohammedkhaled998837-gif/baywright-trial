"""
Setting or clearing the note on an order.

The note is where the thing that does not fit a line goes: "call before delivery", "leave
with the porter", "customer is closed on Fridays". It is written when the order is taken and
could not be corrected, so a promise made on the phone after the order was entered stayed in
somebody's head instead of on the document the picker reads.

The note is replaced whole, and an empty one clears it. Only an order that has not shipped
takes a new note: a shipped order has left the building and the note no longer steers
anything.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.clock import Clock, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.spec.enums import OrderStatus
from baywright.store import audit, orders, support

MAX_ROWS: Final[int] = 500
CLOSED: Final[tuple[OrderStatus, ...]] = (OrderStatus.SHIPPED, OrderStatus.CANCELLED)
MAX_NOTE: Final[int] = 500


@dataclass(frozen=True, slots=True)
class NoteChange:
    """One change to an order's note: the number, the old note and the new one."""

    number: str
    before: str
    after: str


def set_note(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    order_id: str,
    note: str | None,
) -> NoteChange:
    """Record a note on an order, or clear it when there is nothing to say."""
    current = orders.require(tx, order_id)
    if current.status in CLOSED:
        raise ConflictError(
            "a closed order has left the building",
            number=current.number,
            status=current.status.value,
        )
    cleaned = None if note is None or not note.strip() else note.strip()
    if cleaned is not None and len(cleaned) > MAX_NOTE:
        raise ConflictError("the note is too long", length=len(cleaned), limit=MAX_NOTE)
    support.set_column(
        tx,
        table="outbound_order",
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
        action="order.note",
        entity="order",
        entity_id=current.id,
        detail={"number": current.number, "before": current.note or "", "after": cleaned or ""},
    )
    return NoteChange(number=current.number, before=current.note or "", after=cleaned or "")
