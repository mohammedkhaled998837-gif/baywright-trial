"""
Blocked items that are still on open orders.

Blocking an item stops new orders from naming it. It does not touch the orders that already
do, so the blocked item sits on a live order that will fail at allocation or, worse, get
picked from stock the block was meant to protect. Nothing on the order page says the item is
blocked, and nothing on the item page says it is still ordered.

Every blocked item that appears on an order which has not shipped is listed, with how many
orders name it, so the list can be worked through before the picker finds it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import OrderStatus, RecordStatus
from baywright.store import items, support

MAX_ROWS: Final[int] = 500

LIVE_STATES: Final[tuple[OrderStatus, ...]] = (
    OrderStatus.DRAFT,
    OrderStatus.OPEN,
    OrderStatus.PICKED,
)


@dataclass(frozen=True, slots=True)
class OrderedBlocked:
    """One blocked item still on live orders: its SKU, name and how many orders name it."""

    sku: str
    name: str
    orders: int


def blocked_on_orders(tx: Transaction) -> list[OrderedBlocked]:
    """Every blocked item that a live order names, the most orders first."""
    support.check_page_size(MAX_ROWS)
    blocked = {
        item.id: item for item in items.list_items(tx, status=RecordStatus.BLOCKED, limit=MAX_ROWS)
    }
    if not blocked:
        return []
    statement = (
        "SELECT line.item_id AS item_id, COUNT(DISTINCT owner.id) AS orders "
        "FROM order_line line "
        "JOIN outbound_order owner ON owner.id = line.order_id "
        "WHERE owner.status IN (?, ?, ?) "
        "GROUP BY line.item_id"
    )
    counted: dict[str, int] = {}
    for row in tx.query_all(statement, tuple(state.value for state in LIVE_STATES)):
        counted[str(row["item_id"])] = int(row["orders"])
    found = [
        OrderedBlocked(sku=item.sku, name=item.name, orders=counted[item_id])
        for item_id, item in blocked.items()
        if item_id in counted
    ]
    return sorted(found, key=lambda row: (-row.orders, row.sku))
