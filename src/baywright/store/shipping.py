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

from dataclasses import dataclass, replace
from datetime import datetime, timezone

from baywright.clock import Clock, expiry_day
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.enums import MoveKind, OrderStatus
from baywright.store import orders, packing, picking, stock, support, warehouse

REFERENCE: str = "order"
LATEST: datetime = datetime.max.replace(tzinfo=timezone.utc)


@dataclass(frozen=True, slots=True)
class Shipment:
    """What one order shipped, and how much of it."""

    order_id: str
    quantity: Quantity
    moves: int
    shortage: Quantity = Quantity(0)


def _staged(
    tx: Transaction, *, order: orders.Order, staging_id: str, item_id: str
) -> list[stock.OnHand]:
    """Only the units this order picked, less any it has already shipped."""
    picked = {
        support.text_or_none(row["lot_id"]): int(row["units"])
        for row in tx.query_all(
            "SELECT lot_id, SUM(quantity_milli) AS units FROM stock_move "
            "WHERE reference_type = ? AND reference_id = ? AND item_id = ? "
            "AND location_id = ? AND owner_id = ? GROUP BY lot_id",
            (REFERENCE, order.id, item_id, staging_id, order.customer_id),
        )
    }
    rows = []
    for entry in stock.on_hand(
        tx, item_id=item_id, location_id=staging_id, owner_id=order.customer_id
    ):
        units = min(picked.get(entry.lot_id, 0), entry.quantity.milli)
        if units > 0:
            rows.append(replace(entry, quantity=Quantity(units)))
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
    demand: dict[str, int] = {}
    for line in lines:
        demand[line.item_id] = demand.get(line.item_id, 0) + line.quantity.milli
    short = Quantity(0)
    for item_id, amount in demand.items():
        staged = Quantity(
            sum(
                entry.quantity.milli
                for entry in _staged(tx, order=order, staging_id=staging.id, item_id=item_id)
            )
        )
        if staged.milli < amount:
            short = Quantity(short.milli + amount - staged.milli)
            if not allow_short:
                raise ConflictError(
                    "staging does not hold this order",
                    order_id=order.id,
                    item_id=item_id,
                    staged=staged.format(),
                    ordered=Quantity(amount).format(),
                )
    offset = warehouse.offset_hours(tx)
    today = warehouse.calendar_day(tx, clock.now())
    moved = Quantity(0)
    moves = 0
    for item_id, amount in demand.items():
        remaining = amount
        for entry in _staged(tx, order=order, staging_id=staging.id, item_id=item_id):
            if remaining <= 0:
                break
            if entry.expires_at is not None:
                expiry = expiry_day(entry.expires_at, offset_hours=offset)
                if expiry < today:
                    raise ConflictError(
                        f"cannot ship a lot that expired on {expiry}", lot_id=entry.lot_id
                    )
            taken = min(remaining, entry.quantity.milli)
            stock.record(
                tx,
                ids=ids,
                clock=clock,
                actor=actor,
                request=stock.MoveRequest(
                    kind=MoveKind.SHIPMENT,
                    owner_id=order.customer_id,
                    item_id=item_id,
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
