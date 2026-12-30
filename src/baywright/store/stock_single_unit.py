"""
Items holding exactly one unit.

One unit on a shelf is the tail of something: the last of a case, the survivor of a broken
pack, a receipt of a sample. It occupies a location, it is counted at every count, and it
will never fill an order on its own, so it is worth knowing about before a slot is reserved
for it.

Every item whose stock comes to exactly one unit is listed with the places it sits in, the
most scattered first.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, stock, support

MAX_ROWS: Final[int] = 500
ONE_UNIT_MILLI: Final[int] = 1000


@dataclass(frozen=True, slots=True)
class SingleUnitItem:
    """One item down to its last unit: its SKU, the quantity and where it sits."""

    sku: str
    quantity: Quantity
    places: int


def items_with_one_unit(tx: Transaction) -> list[SingleUnitItem]:
    """Every item holding exactly one unit, the most scattered first."""
    support.check_page_size(MAX_ROWS)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    units: dict[str, int] = defaultdict(int)
    places: dict[str, set[str]] = defaultdict(set)
    for row in stock.on_hand(tx, limit=MAX_ROWS):
        units[row.item_id] += row.quantity.milli
        if row.location_id is not None and row.quantity.milli > 0:
            places[row.item_id].add(row.location_id)
    found = [
        SingleUnitItem(
            sku=skus.get(item_id, item_id),
            quantity=Quantity(milli),
            places=len(places[item_id]),
        )
        for item_id, milli in units.items()
        if milli == ONE_UNIT_MILLI
    ]
    return sorted(found, key=lambda row: (-row.places, row.sku))
