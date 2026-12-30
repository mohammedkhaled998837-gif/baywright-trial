"""
Orders that were opened with nothing on them.

An order with no lines is work that does not exist: it will never be allocated, never be
picked and never be billed, and it sits in every count of open orders until somebody closes
it. It happens when an order is created before the customer decides, when the lines were moved
to another order, or when an import wrote the header and not the lines.

Every such order is listed, whatever its state, because a shipped order with no lines is a
shipment somebody made up. The oldest comes first, since it has been wrong the longest.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import orders, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class EmptyOrder:
    """One order with nothing on it: its number and the state it is stuck in."""

    number: str
    status: str
    created_at: str


def orders_without_lines(tx: Transaction) -> list[EmptyOrder]:
    """Every order with no lines, the oldest first."""
    support.check_page_size(MAX_ROWS)
    empty = {
        str(row["order_id"])
        for row in tx.query_all(
            "SELECT o.id AS order_id FROM outbound_order o "
            "LEFT JOIN order_line line ON line.order_id = o.id "
            "WHERE line.id IS NULL GROUP BY o.id",
        )
    }
    if not empty:
        return []
    found = [
        EmptyOrder(
            number=order.number,
            status=order.status.value,
            created_at=order.created_at.isoformat(),
        )
        for order in orders.list_orders(tx, limit=MAX_ROWS)
        if order.id in empty
    ]
    return sorted(found, key=lambda row: (row.created_at, row.number))
