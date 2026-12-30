"""
Blocked items that still have lots on the shelf.

Blocking an item stops it being ordered. The lots behind it stay available, so the stock is
still allocated to nothing, still counted, and still in every total of what the warehouse
holds, while the catalogue says the item may not be sold. That gap is where stock sits for
months: nobody can buy it, and nothing says it is for sale.

Every blocked item with a live lot is listed, with how many lots and the units they carry.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import LotStatus, RecordStatus
from baywright.store import items, lots, stock, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class BlockedWithLots:
    """One blocked item still holding stock: its SKU, how many lots and how many units."""

    sku: str
    lots: int
    quantity: Quantity


def blocked_with_lots(tx: Transaction) -> list[BlockedWithLots]:
    """Every blocked item whose live lots still hold units, the most units first."""
    support.check_page_size(MAX_ROWS)
    blocked = {
        item.id: item for item in items.list_items(tx, status=RecordStatus.BLOCKED, limit=MAX_ROWS)
    }
    if not blocked:
        return []
    live_lots = {
        lot.id
        for lot in lots.list_lots(tx, status=LotStatus.AVAILABLE, limit=MAX_ROWS)
        if lot.item_id in blocked
    }
    if not live_lots:
        return []
    lots_per_item: dict[str, set[str]] = defaultdict(set)
    units: dict[str, int] = defaultdict(int)
    for row in stock.on_hand(tx, limit=MAX_ROWS):
        if row.lot_id is not None and row.lot_id in live_lots and row.quantity.milli > 0:
            lots_per_item[row.item_id].add(row.lot_id)
            units[row.item_id] += row.quantity.milli
    found = [
        BlockedWithLots(
            sku=blocked[item_id].sku,
            lots=len(lot_ids),
            quantity=Quantity(units[item_id]),
        )
        for item_id, lot_ids in lots_per_item.items()
        if item_id in blocked
    ]
    return sorted(found, key=lambda row: (-row.quantity.milli, row.sku))
