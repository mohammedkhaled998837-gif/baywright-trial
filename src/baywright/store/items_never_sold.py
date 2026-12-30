"""
Items that were bought and never ordered.

An item nobody has ever ordered is stock bought on a hope: it takes a place on a shelf, it is
counted at every count, and it has never earned anything. It is not the same as an item that
has stopped moving, because it never started, and the difference matters: one is a change in
demand and the other is a buying mistake that has been sitting there since the day it arrived.

Only active items are listed, and only those that have never appeared on an order line.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import RecordStatus
from baywright.store import items, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class NeverSold:
    """One item never ordered: its SKU and what it is called."""

    sku: str
    name: str


def items_never_ordered(tx: Transaction) -> list[NeverSold]:
    """Every active item that has never been on an order line, by SKU."""
    support.check_page_size(MAX_ROWS)
    ordered = {
        str(row["item_id"]) for row in tx.query_all("SELECT DISTINCT item_id FROM order_line")
    }
    found = [
        NeverSold(sku=item.sku, name=item.name)
        for item in items.list_items(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if item.id not in ordered
    ]
    return sorted(found, key=lambda row: row.sku)
