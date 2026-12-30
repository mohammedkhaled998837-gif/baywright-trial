"""
Rejected lots that still hold stock.

Rejecting a lot stops allocation from taking it, which is what a rejection is for. It does not
take the units off the shelf: they sit in the location, they are counted at every count, and
they appear in no shortage because the allocator cannot see them. That is money the warehouse
is holding with nothing to do with it, and the only way to find it today is to read the lot
list beside the stock list by hand.

Every rejected lot with units on hand is listed, the one holding most first.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import LotStatus
from baywright.store import items, lots, stock, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class RejectedStock:
    """One rejected lot still on the shelf: its code, the item and how much is left."""

    code: str
    sku: str
    quantity: Quantity


def lots_with_stock(tx: Transaction) -> list[RejectedStock]:
    """Every rejected lot with units on hand, the most units first."""
    support.check_page_size(MAX_ROWS)
    rejected = {
        lot.id: lot for lot in lots.list_lots(tx, status=LotStatus.REJECTED, limit=MAX_ROWS)
    }
    if not rejected:
        return []
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    totals: dict[str, int] = defaultdict(int)
    for row in stock.on_hand(tx, limit=MAX_ROWS):
        if row.lot_id is not None and row.lot_id in rejected:
            totals[row.lot_id] += row.quantity.milli
    found = [
        RejectedStock(
            code=rejected[lot_id].code,
            sku=skus.get(rejected[lot_id].item_id, rejected[lot_id].item_id),
            quantity=Quantity(milli),
        )
        for lot_id, milli in totals.items()
        if milli > 0
    ]
    return sorted(found, key=lambda row: (-row.quantity.milli, row.code))
