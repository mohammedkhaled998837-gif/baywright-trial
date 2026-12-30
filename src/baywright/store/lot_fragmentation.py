"""
Items whose stock is spread over too many lots.

Every lot is a separate decision at pick time: the picker walks to each one, the allocator
sorts them by date, and a count has to reconcile each separately. An item held in four or
more lots is usually the result of receiving it in dribs rather than the shape of the
demand, and the cost is paid on every order for it.

Items are listed with the number of lots holding stock and the units across them, the most
fragmented first.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, stock, support

MAX_ROWS: Final[int] = 500
FRAGMENTED_AT: Final[int] = 4


@dataclass(frozen=True, slots=True)
class FragmentedItem:
    """One item spread over many lots: its SKU, how many lots and how many units."""

    sku: str
    lots: int
    quantity: Quantity


def fragmented_items(tx: Transaction) -> list[FragmentedItem]:
    """Every item whose stock sits in four or more lots, the most lots first."""
    support.check_page_size(MAX_ROWS)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    lots_per_item: dict[str, set[str]] = defaultdict(set)
    units: dict[str, int] = defaultdict(int)
    for row in stock.on_hand(tx, limit=MAX_ROWS):
        if row.lot_id is None or row.quantity.milli <= 0:
            continue
        lots_per_item[row.item_id].add(row.lot_id)
        units[row.item_id] += row.quantity.milli
    found = [
        FragmentedItem(
            sku=skus.get(item_id, item_id),
            lots=len(lot_ids),
            quantity=Quantity(units[item_id]),
        )
        for item_id, lot_ids in lots_per_item.items()
        if len(lot_ids) >= FRAGMENTED_AT
    ]
    return sorted(found, key=lambda row: (-row.lots, row.sku))
