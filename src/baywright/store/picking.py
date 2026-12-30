"""Picking: turning an allocation plan into stock that has left the shelf.

Allocation proposes; picking commits. A pick moves each proposed quantity from
the location it sits in to the staging location, as two ledger rows under one
reference, so the total never changes and the shelf stops claiming stock that is
already in a tote.

A pick needs a staging location. Without one the stock would have nowhere to go
that a later command could name, and "picked" would be a state the ledger cannot
describe, so picking refuses instead of inventing a place.

A pick is all-or-nothing unless the operator says otherwise. ``allow_short``
turns a shortage into a reported shortfall: what the shelf can cover goes to
staging, the rest stays on the order, and the result says how much is missing.
The ledger and the paperwork then agree on what actually moved, which is the only
honest way to ship three of four cases when three is all there is.
"""

from __future__ import annotations

from dataclasses import dataclass

from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.enums import LocationKind, MoveKind, OrderStatus, RecordStatus
from baywright.store import allocation, orders, stock
from baywright.store import locations as location_store

REFERENCE: str = "order"


@dataclass(frozen=True, slots=True)
class PickResult:
    """What picking one order moved, and where it went."""

    order_id: str
    staging_id: str
    moved: Quantity
    shortage: Quantity = Quantity(0)


def staging_location(tx: Transaction) -> location_store.Location:
    """The staging location picks are sent to, or a typed refusal."""
    for place in location_store.list_locations(
        tx, kind=LocationKind.STAGING, status=RecordStatus.ACTIVE
    ):
        return place
    raise ConflictError(
        "picking needs a staging location",
        hint="add one with 'bay location add --kind staging'",
    )


def pick(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    order_id: str,
    strategy: allocation.Strategy = allocation.Strategy.FEFO,
    allow_short: bool = False,
) -> PickResult:
    """Pick an order: refuse a shortage, or report it when the operator allows one."""
    order = orders.ensure_status(
        orders.require(tx, order_id), expected=OrderStatus.OPEN, purpose="picking"
    )
    plan = allocation.plan_order(tx, order_id=order.id, strategy=strategy, now=clock.now())
    if not plan.is_covered:
        if not allow_short:
            raise ConflictError(
                "the warehouse cannot cover this order",
                order_id=order.id,
                shortage=plan.shortage.format(),
            )
        if not any(line.picks for line in plan.lines):
            raise ConflictError(
                "the warehouse has nothing for this order",
                order_id=order.id,
                shortage=plan.shortage.format(),
            )
    staging = staging_location(tx)
    tx.execute("DELETE FROM reservation WHERE order_id = ?", (order.id,))
    moved = Quantity(0)
    for line in plan.lines:
        for proposed in line.picks:
            _transfer(
                tx,
                ids=ids,
                clock=clock,
                actor=actor,
                order=order,
                source=proposed.location_id,
                target=staging.id,
                item_id=proposed.item_id,
                lot_id=proposed.lot_id,
                quantity=proposed.quantity,
            )
            moved = Quantity(moved.milli + proposed.quantity.milli)
    orders.mark_picked(tx, ids=ids, clock=clock, actor=actor, order=order)
    return PickResult(order_id=order.id, staging_id=staging.id, moved=moved, shortage=plan.shortage)


def _transfer(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    order: orders.Order,
    source: str,
    target: str,
    item_id: str,
    lot_id: str | None,
    quantity: Quantity,
) -> None:
    """Move stock off a shelf and into staging under one reference."""
    for location_id, signed in ((source, Quantity(-quantity.milli)), (target, quantity)):
        stock.record(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            request=stock.MoveRequest(
                kind=MoveKind.PICK,
                owner_id=order.customer_id,
                item_id=item_id,
                quantity=signed,
                reference_type=REFERENCE,
                reference_id=order.id,
                lot_id=lot_id,
                location_id=location_id,
                note=f"order {order.number}",
            ),
        )
