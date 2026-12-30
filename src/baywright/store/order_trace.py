"""
Every movement one order caused.

An order is a promise that becomes stock leaving the building, and the moves are where that
happens: the allocation sets stock aside, the pick moves it to staging and the shipment
takes it out. Reading them together is how a customer's question ("where is my order") gets
a factual answer, and how a short delivery is traced to the pick that was short.

Every move whose document is one order is listed oldest first with the item and the
quantity.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, orders, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class OrderMove:
    """One move behind one order: when, what kind, which item and how much."""

    at: str
    kind: str
    sku: str
    quantity: Quantity


def trace(tx: Transaction, *, number: str) -> list[OrderMove]:
    """Every move one order caused, oldest first."""
    support.check_page_size(MAX_ROWS)
    order = orders.require_by_number(tx, number)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    statement = (
        "SELECT occurred_at, kind, item_id, quantity_milli FROM stock_move "
        "WHERE reference_id = ? ORDER BY occurred_at, id"
    )
    return [
        OrderMove(
            at=str(row["occurred_at"]),
            kind=str(row["kind"]),
            sku=skus.get(str(row["item_id"]), str(row["item_id"])),
            quantity=Quantity(int(row["quantity_milli"])),
        )
        for row in tx.query_all(statement, (order.id,))
    ]
