"""
Items holding stock that nobody set a reorder point for.

A reorder point is how the warehouse knows an item is running out. An item with stock and no
point is one that will be discovered empty on the day somebody wants it, because nothing was
watching: the reorder page cannot list it, the cover page cannot count it, and the first sign is
a shortage.

Only items with units on hand are listed, and only the ones with no point set. An item with
nothing on hand and no point is an item nobody stocks, which is a decision and not a gap.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import items, stock, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class NoReorderPoint:
    """One item with stock and no reorder point: how much it holds."""

    sku: str
    units: int


def stocked_items(tx: Transaction) -> list[NoReorderPoint]:
    """Every stocked item with no reorder point, the one holding most units first."""
    support.check_page_size(MAX_ROWS)
    stocked: dict[str, int] = {}
    for on_hand in stock.by_location(tx, limit=MAX_ROWS).values():
        for entry in on_hand:
            held = entry.quantity.milli // 1000
            if held <= 0:
                continue
            stocked[entry.item_id] = stocked.get(entry.item_id, 0) + held
    if not stocked:
        return []
    found = [
        NoReorderPoint(sku=item.sku, units=stocked[item.id])
        for item in items.list_items(tx, limit=MAX_ROWS)
        if item.id in stocked and item.reorder_point is None
    ]
    return sorted(found, key=lambda row: (-row.units, row.sku))
