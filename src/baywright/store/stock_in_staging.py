"""Stock that is sitting in staging.

Staging is a place stock passes through: it goes in when an order is picked and out when the order
ships. Stock that stays there is neither on the shelf nor gone, so it is missing from every pick, it
occupies the space the next wave needs, and a count of the shelves cannot find it. It happens when a
picked order is cancelled, when a shipment is refused, and when a putaway was aimed at staging.

Every item with units in a staging location is listed, the one holding most first.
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
class StagedStock:
    """One item waiting in staging: its SKU, how much and where it sits."""

    sku: str
    quantity: Quantity
    places: int


def stock_waiting(tx: Transaction) -> list[StagedStock]:
    """Every item with units in staging, the most units first."""
    support.check_page_size(MAX_ROWS)
    staged = {
        place.id
        for place in locations.list_locations(tx, kind=LocationKind.STAGING, limit=MAX_ROWS)
    }
    if not staged:
        return []
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    totals: dict[str, int] = defaultdict(int)
    places: dict[str, set[str]] = defaultdict(set)
    for row in stock.on_hand(tx, limit=MAX_ROWS):
        if row.location_id is not None and row.location_id in staged:
            totals[row.item_id] += row.quantity.milli
            places[row.item_id].add(row.location_id)
    found = [
        StagedStock(
            sku=skus.get(item_id, item_id),
            quantity=Quantity(milli),
            places=len(places[item_id]),
        )
        for item_id, milli in totals.items()
        if milli > 0
    ]
    return sorted(found, key=lambda row: (-row.quantity.milli, row.sku))
