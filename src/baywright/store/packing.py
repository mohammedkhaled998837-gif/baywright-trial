"""Packing: the step between a picked order and a shipment.

Picking puts the goods in staging and shipping takes them out of the building.
Packing is the person who checks the tote: the quantity that is actually in the
box, recorded against the order, before anything is loaded.

The record is one row per order and it is written once. Shipping asks for it, so
an order cannot leave without somebody having confirmed what is in it - which is
the whole point of the step - and a second confirmation is refused rather than
overwriting the first, because a pack that can be silently re-stated is not
evidence of anything.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from baywright.clock import Clock, from_text, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.enums import OrderStatus
from baywright.store import audit, orders, picking, stock, support

PACK_PREFIX: str = "pak"


@dataclass(frozen=True, slots=True)
class PackConfirmation:
    """What one person confirmed was in the box, and when."""

    id: str
    order_id: str
    quantity: Quantity
    packed_at: datetime
    created_at: datetime
    updated_at: datetime


def _to_pack(row: sqlite3.Row) -> PackConfirmation:
    return PackConfirmation(
        id=str(row["id"]),
        order_id=str(row["order_id"]),
        quantity=Quantity(int(row["quantity_milli"])),
        packed_at=from_text(str(row["packed_at"])),
        created_at=from_text(str(row["created_at"])),
        updated_at=from_text(str(row["updated_at"])),
    )


def staged_for(tx: Transaction, *, order_id: str) -> Quantity:
    """How much of this order is sitting in staging, ready to be packed."""
    staging = picking.staging_location(tx)
    item_ids = {line.item_id for line in orders.lines_of(tx, order_id)}
    return Quantity(
        sum(
            entry.quantity.milli
            for entry in stock.on_hand(tx, location_id=staging.id)
            if entry.item_id in item_ids and entry.quantity.is_positive()
        )
    )


def find(tx: Transaction, *, order_id: str) -> PackConfirmation | None:
    """The confirmation recorded for this order, or ``None``."""
    row = tx.query_one("SELECT * FROM pack_confirmation WHERE order_id = ?", (order_id,))
    return None if row is None else _to_pack(row)


def require(tx: Transaction, *, order_id: str) -> PackConfirmation:
    """The confirmation for this order, or a typed refusal naming the missing step."""
    found = find(tx, order_id=order_id)
    if found is None:
        raise ConflictError(
            "shipping needs a packed order",
            order_id=order_id,
            hint="confirm the contents with 'bay pack NUMBER'",
        )
    return found


def pack(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, order_id: str
) -> PackConfirmation:
    """Record that the picked order's contents have been confirmed."""
    order = orders.ensure_status(
        orders.require(tx, order_id), expected=OrderStatus.PICKED, purpose="packing"
    )
    if find(tx, order_id=order.id) is not None:
        raise ConflictError("this order is already packed", order_id=order.id)
    quantity = staged_for(tx, order_id=order.id)
    if not quantity.is_positive():
        raise ConflictError(
            "there is nothing in staging for this order",
            order_id=order.id,
            hint="pick the order before packing it",
        )
    pack_id = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="pack_confirmation",
        prefix=PACK_PREFIX,
        values={
            "order_id": order.id,
            "quantity_milli": quantity.milli,
            "packed_at": to_text(clock.now()),
        },
        detail={
            "order": order.number,
            "quantity": quantity.format(),
        },
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="order.packed",
        entity="order",
        entity_id=order.id,
        detail={"number": order.number, "quantity": quantity.format()},
    )
    row = support.require_row(
        tx, table="pack_confirmation", identifier=pack_id, entity="pack confirmation"
    )
    return _to_pack(row)
