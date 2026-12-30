"""The locations holding nothing: space that is being paid for and not used.

A warehouse grows by adding locations, and the ones that stay empty are the easiest cost to
see and the hardest to notice - a shelf with nothing on it looks like a shelf waiting for the
next delivery, right up until the year ends. This reads the ledger once and names the
locations that hold no stock at all, with the capacity that is going spare.

It counts every kind of location, staging and receiving included, because the question is
what the building is holding, and a staging lane nobody uses is as much a waste as an aisle.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import locations, stock

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class EmptyLocation:
    """One location with nothing in it."""

    code: str
    kind: str
    capacity: Quantity


def report(tx: Transaction) -> list[EmptyLocation]:
    """Every location holding no stock, the biggest first."""
    used: dict[str, int] = {}
    for entry in stock.on_hand(tx, limit=MAX_ROWS):
        if entry.location_id is None:
            continue
        used[entry.location_id] = used.get(entry.location_id, 0) + entry.quantity.milli
    found: list[EmptyLocation] = []
    for place in locations.list_locations(tx, limit=MAX_ROWS):
        if used.get(place.id, 0) != 0:
            continue
        found.append(EmptyLocation(code=place.code, kind=place.kind.value, capacity=place.capacity))
    return sorted(found, key=lambda row: (-row.capacity.milli, row.code))
