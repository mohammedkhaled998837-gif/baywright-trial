"""
Which shelves are holding the stock that goes off soon.

Expiring stock is a date problem until somebody has to find it: the pallet has to be walked
to, checked and moved forward before the date arrives. Grouping the expiring lots by the
place holding them turns the date problem into a round of the warehouse.

The window is the same one the expiry page uses, and stock with no place is counted under
the dock, because that is where it physically is while nobody has put it away.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import expiry_soon
from baywright.store.history import historical

UNPLACED: Final[str] = "unplaced"


@dataclass(frozen=True, slots=True)
class PlaceExpiry:
    """One place: how many expiring lots it holds and how much stock that is."""

    place: str
    lots: int
    quantity: Quantity
    soonest: date


@dataclass(frozen=True, slots=True)
class ExpiryByPlace:
    """Every place holding stock that expires in the window, the soonest date first."""

    as_of: date
    within_days: int
    places: list[PlaceExpiry]

    @property
    def quantity(self) -> Quantity:
        """How much stock expires inside the window."""
        total = Quantity.zero()
        for place in self.places:
            total = total + place.quantity
        return total

    @property
    def walk(self) -> int:
        """How many places somebody has to visit."""
        return len(self.places)


@historical
def report(
    tx: Transaction,
    *,
    as_of: date,
    within_days: int = expiry_soon.DEFAULT_DAYS,
    limit: int | None = None,
) -> ExpiryByPlace:
    """Read the expiring stock and add it up per place."""
    found = expiry_soon.report(tx, as_of=as_of, within_days=within_days, limit=limit)
    counted: dict[str, tuple[int, int, date]] = {}
    for row in found.rows:
        place = row.place or UNPLACED
        count, total, soonest = counted.get(place, (0, 0, row.expires_on))
        counted[place] = (count + 1, total + row.quantity.milli, min(soonest, row.expires_on))
    rows = [
        PlaceExpiry(place=place, lots=count, quantity=Quantity(total), soonest=soonest)
        for place, (count, total, soonest) in counted.items()
    ]
    rows.sort(key=lambda row: (row.soonest, row.place))
    return ExpiryByPlace(as_of=as_of, within_days=within_days, places=rows)
