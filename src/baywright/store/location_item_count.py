"""How many kinds of item each place holds.

A place holding one kind of item is a place that can be picked without reading a label; a place
holding forty kinds is a place where every pick is a search. The shelf ledger carries the item and
the place for every lot, so the number of kinds in a place is a count over rows that exist.

The count is of kinds, not of units: a place with a thousand units of one item is one kind and one
pick. A place with nothing in it is not a row, because it holds no kinds.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import locations, stock

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class PlaceKinds:
    """One place: how many kinds of item sit in it and how many units they come to."""

    code: str
    kinds: int
    units: int


def by_location(tx: Transaction) -> list[PlaceKinds]:
    """Each place with stock, the one holding most kinds first."""
    codes = {place.id: place.code for place in locations.list_locations(tx, limit=MAX_ROWS)}
    kinds: dict[str, set[str]] = {}
    units: dict[str, int] = {}
    for location_id, on_hand in stock.by_location(tx, limit=MAX_ROWS).items():
        for entry in on_hand:
            held = entry.quantity.milli // 1000
            if held <= 0:
                continue
            kinds.setdefault(location_id, set()).add(entry.item_id)
            units[location_id] = units.get(location_id, 0) + held
    found = [
        PlaceKinds(code=codes.get(place_id, place_id), kinds=len(what), units=units[place_id])
        for place_id, what in kinds.items()
    ]
    return sorted(found, key=lambda row: (-row.kinds, row.code))
