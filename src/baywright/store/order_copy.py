"""
Copying an order into a new draft.

Half of what a warehouse ships is the same order as last time: the same customer, the same
items, the same quantities. Repeating it means reading the old order and typing every line
again, which is where a quantity gets transposed and a customer receives the wrong pallet.

A copy takes the customer and the lines of one order into a new draft with a number of its
own. It copies what was ordered, not what happened: no allocation, no pick and no dates from
the original.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.order import OrderSpec
from baywright.store import items, orders, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CopiedOrder:
    """A draft copied from another order: its number, the source and how many lines came over."""

    number: str
    source: str
    lines: int


def copy(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    source_number: str,
    number: str,
    requested_at: datetime | None = None,
) -> CopiedOrder:
    """Copy one order's customer and lines into a new draft."""
    support.check_page_size(MAX_ROWS)
    source = orders.require_by_number(tx, source_number)
    spec = OrderSpec(number=number, customer_id=source.customer_id, requested_at=requested_at)
    created = orders.create(tx, ids=ids, clock=clock, actor=actor, spec=spec)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    copied = 0
    for line in orders.lines_of(tx, header_id=source.id):
        orders.add_line(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            order_id=created.id,
            item_sku=skus[line.item_id],
            quantity_milli=line.quantity.milli,
        )
        copied += 1
    return CopiedOrder(number=created.number, source=source.number, lines=copied)


def quantities(tx: Transaction, *, source_number: str) -> list[tuple[str, Quantity]]:
    """The lines of one order as SKU and quantity, which is what a copy carries over."""
    source = orders.require_by_number(tx, source_number)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    return [
        (skus[line.item_id], line.quantity) for line in orders.lines_of(tx, header_id=source.id)
    ]
