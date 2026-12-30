"""
Stock held in quarantine.

Quarantine is where stock goes when nobody trusts it yet: a delivery that arrived damaged, a
batch the supplier is querying, units a count could not explain. The point of the place is
that the stock leaves it, one way or the other. Stock that stays there is money frozen in a
corner of the building, absent from every pick, and it is counted as held in every total
without anybody saying why.

Every item with units in a quarantine location is listed, the one holding most first.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import LocationKind
from baywright.store import items, locations, stock, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class QuarantinedStock:
    """One item held in quarantine: its SKU, how much and in how many places."""

    sku: str
    quantity: Quantity
    places: int


def stock_held(tx: Transaction) -> list[QuarantinedStock]:
    """Every item with units in quarantine, the most units first."""
    support.check_page_size(MAX_ROWS)
    held = {
        place.id
        for place in locations.list_locations(tx, kind=LocationKind.QUARANTINE, limit=MAX_ROWS)
    }
    if not held:
        return []
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    totals: dict[str, int] = defaultdict(int)
    places: dict[str, set[str]] = defaultdict(set)
    for row in stock.on_hand(tx, limit=MAX_ROWS):
        if row.location_id is not None and row.location_id in held:
            totals[row.item_id] += row.quantity.milli
            places[row.item_id].add(row.location_id)
    found = [
        QuarantinedStock(
            sku=skus.get(item_id, item_id),
            quantity=Quantity(milli),
            places=len(places[item_id]),
        )
        for item_id, milli in totals.items()
        if milli > 0
    ]
    return sorted(found, key=lambda row: (-row.quantity.milli, row.sku))
