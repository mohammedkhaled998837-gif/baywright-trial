"""
Setting or clearing the day a customer asked for.

The requested date is the promise the warehouse works to: it decides what is picked first
and what counts as late. It is set when the order is written, and a customer who brings a
delivery forward or pushes it back had no way to say so - the order was cancelled and
rewritten, which loses its lines and its note.

The new date is recorded on an order that has not shipped: a shipped order already met
whatever date it had, and changing it would rewrite history rather than plan work.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.clock import Clock, day_of, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.spec.enums import OrderStatus
from baywright.store import audit, orders, support, warehouse

MAX_ROWS: Final[int] = 500
CLOSED: Final[tuple[OrderStatus, ...]] = (OrderStatus.SHIPPED, OrderStatus.CANCELLED)


@dataclass(frozen=True, slots=True)
class RequestedChange:
    """One change to an order's requested day: the number, the old date and the new one."""

    number: str
    before: str
    after: str


def set_requested(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    order_id: str,
    requested_at: datetime | None,
) -> RequestedChange:
    """Record the day a customer asked for, or clear it when nothing was promised."""
    offset = warehouse.offset_hours(tx)
    current = orders.require(tx, order_id)
    if current.status in CLOSED:
        raise ConflictError(
            "a closed order already met the date it had",
            number=current.number,
            status=current.status.value,
        )
    if requested_at is not None and day_of(requested_at, offset_hours=offset) < day_of(
        current.created_at, offset_hours=offset
    ):
        raise ConflictError(
            "an order cannot be wanted before it was taken",
            number=current.number,
            requested_on=day_of(requested_at, offset_hours=offset).isoformat(),
            taken_on=day_of(current.created_at, offset_hours=offset).isoformat(),
        )
    support.set_column(
        tx,
        table="outbound_order",
        identifier=current.id,
        column="requested_at",
        value=None if requested_at is None else to_text(requested_at),
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="order.requested",
        entity="order",
        entity_id=current.id,
        detail={
            "number": current.number,
            "before": "" if current.requested_at is None else to_text(current.requested_at),
            "after": "" if requested_at is None else to_text(requested_at),
        },
    )
    return RequestedChange(
        number=current.number,
        before=""
        if current.requested_at is None
        else day_of(current.requested_at, offset_hours=offset).isoformat(),
        after="" if requested_at is None else day_of(requested_at, offset_hours=offset).isoformat(),
    )
