"""Shipping: what was picked leaves the building.

A shipment is the only move that takes stock out of the warehouse for good, so it
is the one place a negative quantity leaves the ledger without a matching
positive one. The stock comes out of staging, lot by lot, in the same order
allocation would have taken it, so the order that was picked is the order that
ships.

An order that is short in staging is refused rather than part-shipped: a customer
who receives three of four cases is a support call, and the ledger would have to
be corrected afterwards by hand. ``allow_short`` is the operator saying they know
about the gap: the staged quantity ships, the shipment reports the shortfall, and
the order closes with a number that matches what left the building.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.enums import MoveKind, OrderStatus
from baywright.store import orders, packing, picking, stock

REFERENCE: str = "order"
LATEST: datetime = datetime.max.replace(tzinfo=timezone.utc)


@dataclass(frozen=True, slots=True)
class Shipment:
    """What one order shipped, and how much of it."""

    order_id: str
    quantity: Quantity
    moves: int
    shortage: Quantity = Quantity(0)


def _staged(tx: Transaction, *, staging_id: str, item_id: str) -> list[stock.OnHand]:
    """The staged stock of one item, soonest-expiring lot first."""
    rows = [
        entry
        for entry in stock.on_hand(tx, item_id=item_id, location_id=staging_id)
        if entry.quantity.is_positive()
    ]
    rows.sort(key=lambda entry: (entry.expires_at is None, entry.expires_at or LATEST))
    return rows


def ship(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    order_id: str,
    allow_short: bool = False,
) -> Shipment:
    """Ship a picked order out of staging, or refuse if staging is short."""
    order = orders.ensure_status(
        orders.require(tx, order_id), expected=OrderStatus.PICKED, purpose="shipping"
    )
    # Somebody has to have looked inside the tote before it leaves the building.
    packing.require(tx, order_id=order.id)
    staging = picking.staging_location(tx)
    lines = orders.lines_of(tx, order.id)
    short = Quantity(0)
    for line in lines:
        staged = Quantity(
            sum(
                entry.quantity.milli
                for entry in _staged(tx, staging_id=staging.id, item_id=line.item_id)
            )
        )
        if staged.milli < line.quantity.milli:
            short = Quantity(short.milli + line.quantity.milli - staged.milli)
            if not allow_short:
                raise ConflictError(
                    "staging does not hold this order",
                    order_id=order.id,
                    item_id=line.item_id,
                    staged=staged.format(),
                    ordered=line.quantity.format(),
                )
    moved = Quantity(0)
    moves = 0
    for line in lines:
        remaining = line.quantity.milli
        for entry in _staged(tx, staging_id=staging.id, item_id=line.item_id):
            if remaining <= 0:
                break
            taken = min(remaining, entry.quantity.milli)
            stock.record(
                tx,
                ids=ids,
                clock=clock,
                actor=actor,
                request=stock.MoveRequest(
                    kind=MoveKind.SHIPMENT,
                    item_id=line.item_id,
                    quantity=Quantity(-taken),
                    reference_type=REFERENCE,
                    reference_id=order.id,
                    lot_id=entry.lot_id,
                    location_id=staging.id,
                    note=f"order {order.number}",
                ),
            )
            remaining -= taken
            moved = Quantity(moved.milli + taken)
            moves += 1
    orders.mark_shipped(tx, ids=ids, clock=clock, actor=actor, order=order)
    return Shipment(order_id=order.id, quantity=moved, moves=moves, shortage=short)
