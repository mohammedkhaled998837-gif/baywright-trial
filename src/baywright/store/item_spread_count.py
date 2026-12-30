"""How many places each item is sitting in.

An item spread over one shelf is a pick, and the same item spread over six shelves is six picks for
one order line. The shelf ledger already says where every lot is, so the number of places an item
occupies is a count over rows that exist, and nothing has to be recorded twice.

An item with nothing on hand is not a row: it occupies no places. The count is of places with units
in them, because a place an item used to be in is not a place it is in.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import items, stock

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ItemPlaces:
    """One item: how many places hold it and how many units it has there in total."""

    sku: str
    places: int
    units: int


def by_item(tx: Transaction) -> list[ItemPlaces]:
    """Each item with stock, the one spread over most places first."""
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    places: dict[str, set[str]] = {}
    units: dict[str, int] = {}
    for on_hand in stock.by_location(tx, limit=MAX_ROWS).values():
        for entry in on_hand:
            held = entry.quantity.milli // 1000
            if held <= 0:
                continue
            places.setdefault(entry.item_id, set()).add(str(entry.location_id))
            units[entry.item_id] = units.get(entry.item_id, 0) + held
    found = [
        ItemPlaces(sku=skus.get(item_id, item_id), places=len(where), units=units.get(item_id, 0))
        for item_id, where in places.items()
    ]
    return sorted(found, key=lambda row: (-row.places, row.sku))
