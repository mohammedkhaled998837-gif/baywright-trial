"""How many different items each location holds: a pick face or a dumping ground.

A location holding two items is a pick face somebody designed. A location holding forty is
where things get put when nobody is looking, and every count of it takes four times as long.
The occupancy page says how full a location is; this says how mixed it is, which is the other
half of whether it is being used the way it was built for.

The count is of distinct items, not of stock lines: five lots of one item is a lot, and a lot is
easy to count. Five items is five decisions on every visit.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import locations, stock

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class LocationMix:
    """One location and how many different items it is holding."""

    code: str
    kind: str
    items: int
    quantity: Quantity


def report(tx: Transaction) -> list[LocationMix]:
    """Every location holding stock, the most mixed first."""
    items: dict[str, set[str]] = {}
    totals: dict[str, int] = {}
    for entry in stock.on_hand(tx, limit=MAX_ROWS):
        if entry.location_id is None:
            continue
        items.setdefault(entry.location_id, set()).add(entry.item_id)
        totals[entry.location_id] = totals.get(entry.location_id, 0) + entry.quantity.milli
    known = {
        place.id: (place.code, place.kind.value)
        for place in locations.list_locations(tx, limit=MAX_ROWS)
    }
    return sorted(
        [
            LocationMix(
                code=known.get(code, (code, ""))[0],
                kind=known.get(code, (code, ""))[1],
                items=len(bucket),
                quantity=Quantity(totals.get(code, 0)),
            )
            for code, bucket in items.items()
        ],
        key=lambda row: (-row.items, row.code),
    )
