"""
Where the held stock is standing.

A hold says what may not be sold; it does not say where the pallet is. Quarantine that is
spread across six shelves is six walks for whoever has to look at it, and a hold on stock
nobody can find is worse than no hold at all.

So the held lots are read from the ledger by the place holding them, and stock that is on
hold but in no place is counted under the dock, because a hold nobody can point at is a hold
nobody checks.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import LotStatus
from baywright.store import locations, lots, stock

MAX_ROWS: Final[int] = 500
NOWHERE: Final[str] = "no place recorded"


@dataclass(frozen=True, slots=True)
class PlaceHold:
    """One place: how many held lots stand there and how much stock."""

    place: str
    lots: int
    quantity: Quantity


@dataclass(frozen=True, slots=True)
class HoldByPlace:
    """Every place holding stock under a hold, the most stock first."""

    places: list[PlaceHold]

    @property
    def lots(self) -> int:
        """How many held lots hold stock."""
        return sum(place.lots for place in self.places)

    @property
    def quantity(self) -> Quantity:
        """How much held stock there is to walk to."""
        total = Quantity.zero()
        for place in self.places:
            total = total + place.quantity
        return total


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> HoldByPlace:
    """Add the held stock up by the place it stands in."""
    codes = {place.id: place.code for place in locations.list_locations(tx, limit=limit)}
    counted: dict[str, tuple[int, int]] = {}
    for lot in lots.list_lots(tx, limit=limit):
        if lot.status is not LotStatus.HOLD:
            continue
        for entry in stock.on_hand(tx, lot_id=lot.id, limit=limit):
            place = codes.get(entry.location_id or "", NOWHERE)
            held, total = counted.get(place, (0, 0))
            counted[place] = (held + 1, total + entry.quantity.milli)
    rows = [
        PlaceHold(place=place, lots=held, quantity=Quantity(total))
        for place, (held, total) in counted.items()
    ]
    rows.sort(key=lambda row: (-row.quantity.milli, row.place))
    return HoldByPlace(places=rows)
