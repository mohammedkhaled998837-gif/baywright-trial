"""
Where the stock that is waiting for a shelf is actually standing.

The chase list says which receipts are waiting; a pallet truck needs the other half: how
much of it is in the receiving bay, how much was moved to staging and never further, and how
much is in no place at all. Those are three different walks.

So the waiting stock is read from the ledger by the place holding it. A move with no place
is counted under the dock, because stock that exists and is nowhere recorded is standing
somewhere.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, locations, stock

MAX_ROWS: Final[int] = 500
NOWHERE: Final[str] = "no place recorded"


@dataclass(frozen=True, slots=True)
class PlaceWaiting:
    """One place: how many items are waiting there and how much stock."""

    place: str
    items: int
    quantity: Quantity


@dataclass(frozen=True, slots=True)
class WaitingByPlace:
    """Every place holding waiting stock, the most stock first."""

    places: list[PlaceWaiting]

    @property
    def quantity(self) -> Quantity:
        """How much stock is waiting in total."""
        total = Quantity.zero()
        for place in self.places:
            total = total + place.quantity
        return total

    @property
    def walk(self) -> int:
        """How many places somebody has to visit."""
        return len(self.places)


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> WaitingByPlace:
    """Read the unplaced stock by the place holding it."""
    codes = {place.id: place.code for place in locations.list_locations(tx, limit=limit)}
    items_seen: dict[str, set[str]] = {}
    totals: dict[str, int] = {}
    for entry in stock.on_hand(tx, unplaced_only=True, limit=limit):
        place = codes.get(entry.location_id or "", NOWHERE)
        totals[place] = totals.get(place, 0) + entry.quantity.milli
        items_seen.setdefault(place, set()).add(entry.item_id)
    rows = [
        PlaceWaiting(place=place, items=len(items_seen[place]), quantity=Quantity(total))
        for place, total in totals.items()
        if total > 0
    ]
    rows.sort(key=lambda row: (-row.quantity.milli, row.place))
    return WaitingByPlace(places=rows)


__all__ = ["MAX_ROWS", "NOWHERE", "PlaceWaiting", "WaitingByPlace", "report", "items"]
