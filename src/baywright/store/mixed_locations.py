"""
Locations holding more than one item.

A location with two items on it is where a pick goes wrong: the label names a code and a
place, and the picker standing in front of it has to read twice. The rule that forbids
mixing exists for that reason, and it is enforced when stock is put away, so a mixed
location usually means the stock arrived another way or the rule was changed after the shelf
was filled.

Every location holding stock of two or more items is listed, with the number of items and
whether the location allows mixing at all.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import locations, stock, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class MixedLocation:
    """One location with several items on it: its code, how many items and if mixing is allowed."""

    code: str
    items: int
    allows_mixing: bool


def mixed_locations(tx: Transaction) -> list[MixedLocation]:
    """Every location holding two or more items, the most items first."""
    support.check_page_size(MAX_ROWS)
    places = {place.id: place for place in locations.list_locations(tx, limit=MAX_ROWS)}
    items_per_place: dict[str, set[str]] = defaultdict(set)
    for row in stock.on_hand(tx, limit=MAX_ROWS):
        if row.location_id is not None and row.quantity.milli > 0:
            items_per_place[row.location_id].add(row.item_id)
    found = [
        MixedLocation(
            code=places[place_id].code,
            items=len(item_ids),
            allows_mixing=places[place_id].allow_mixed_items,
        )
        for place_id, item_ids in items_per_place.items()
        if place_id in places and len(item_ids) > 1
    ]
    return sorted(found, key=lambda row: (-row.items, row.code))
