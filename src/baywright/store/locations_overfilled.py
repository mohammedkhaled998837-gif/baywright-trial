"""
Locations holding more than their capacity.

Capacity is what the putaway rule reads when it decides where stock goes, so a location over
its capacity means the rule was working from a number the shelf does not have: either the
capacity was set too low, or stock arrived in a way that never asked. Either way the next
putaway aimed there will fill a shelf that is already full, and a count of that place will
not match what the book expects.

Every location holding more units than its capacity is listed, with the overflow.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import locations, stock, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class Overfilled:
    """One location over capacity: its code, what it holds, what it may hold and the overflow."""

    code: str
    held: Quantity
    capacity: Quantity
    over: Quantity


def overfilled_locations(tx: Transaction) -> list[Overfilled]:
    """Every location holding more than its capacity, the biggest overflow first."""
    support.check_page_size(MAX_ROWS)
    places = {place.id: place for place in locations.list_locations(tx, limit=MAX_ROWS)}
    units: dict[str, int] = defaultdict(int)
    for row in stock.on_hand(tx, limit=MAX_ROWS):
        if row.location_id is not None and row.location_id in places:
            units[row.location_id] += row.quantity.milli
    found = [
        Overfilled(
            code=places[place_id].code,
            held=Quantity(milli),
            capacity=places[place_id].capacity,
            over=Quantity(milli - places[place_id].capacity.milli),
        )
        for place_id, milli in units.items()
        if place_id in places and milli > places[place_id].capacity.milli
    ]
    return sorted(found, key=lambda row: (-row.over.milli, row.code))
