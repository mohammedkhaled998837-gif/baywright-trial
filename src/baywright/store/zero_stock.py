"""Items on the price list with nothing on the shelf: the promise the warehouse cannot keep.

An active item is a promise that it can be sold. If nothing of it is in the building, the
promise is only as good as the next delivery, and the order that arrives first is the one that
finds out. Nothing on the stock page says this, because a page of quantities shows what is
there rather than what is missing.

So this lists the active items with nothing on hand, and separates the ones somebody has
actually ordered - those are orders already waiting on a delivery - from the ones nobody has
asked for, which are simply empty shelves.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import OrderStatus, RecordStatus
from baywright.store import items as item_store
from baywright.store import orders, stock

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ZeroStockItem:
    """One active item with nothing on hand, and whether anybody is waiting for it."""

    sku: str
    name: str
    waiting_orders: int


def _ordered(tx: Transaction) -> dict[str, int]:
    """How many open order lines each item appears on."""
    waiting: dict[str, int] = {}
    for order in orders.list_orders(tx, limit=MAX_ROWS):
        if order.status is OrderStatus.SHIPPED or order.status is OrderStatus.CANCELLED:
            continue
        for line in orders.lines_of(tx, order.id):
            waiting[line.item_id] = waiting.get(line.item_id, 0) + 1
    return waiting


def report(tx: Transaction) -> list[ZeroStockItem]:
    """Every active item with nothing on hand, the ones somebody ordered first."""
    held: set[str] = set()
    for entry in stock.on_hand(tx, limit=MAX_ROWS):
        if entry.quantity.milli > 0:
            held.add(entry.item_id)
    waiting = _ordered(tx)
    found: list[ZeroStockItem] = []
    for item in item_store.list_items(tx, limit=MAX_ROWS):
        if item.status is not RecordStatus.ACTIVE or item.id in held:
            continue
        found.append(
            ZeroStockItem(
                sku=item.sku,
                name=item.name,
                waiting_orders=waiting.get(item.id, 0),
            )
        )
    return sorted(found, key=lambda row: (-row.waiting_orders, row.sku))
