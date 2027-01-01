"""
Items that were bought and never ordered.

An item nobody has ever ordered is stock bought on a hope: it takes a place on a shelf, it is
counted at every count, and it has never earned anything. It is not the same as an item that
has stopped moving, because it never started, and the difference matters: one is a change in
demand and the other is a buying mistake that has been sitting there since the day it arrived.

Only active items are listed, and only those that have never appeared on an order line.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.store.catalog_checks import ItemName as NeverSold
from baywright.store.catalog_checks import active_items


def items_never_ordered(tx: Transaction) -> list[NeverSold]:
    """Every active item that has never been on an order line, by SKU."""
    ordered = {
        str(row["item_id"]) for row in tx.query_all("SELECT DISTINCT item_id FROM order_line")
    }
    return active_items(tx, lambda item: item.id not in ordered)
