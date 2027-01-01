"""
How long the stock standing in each place has been there.

The item page answers "what have I stopped selling"; this one answers "which shelf is full
of things nobody has touched", which is the question a picker asks when the same aisle keeps
coming up. A place whose oldest pallet is months old is a place where the stock behind that
pallet will be months old too by the time anybody reaches it.

Age is read from the day each holding was received, and a place is judged by its oldest
holding, because fresh stock stacked behind an old pallet does not make the place fresh.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import locations, stock, warehouse
from baywright.store.history import historical

DEFAULT_DAYS: Final[int] = 90


@dataclass(frozen=True, slots=True)
class PlaceAge:
    """One place: how old its oldest holding is and how much of its stock is past the mark."""

    place: str
    oldest_days: int
    old_quantity: Quantity
    quantity: Quantity


@dataclass(frozen=True, slots=True)
class AgeByPlace:
    """Every place holding stock past the mark, the oldest first."""

    as_of: date
    days: int
    rows: list[PlaceAge]

    @property
    def quantity(self) -> Quantity:
        """How much stock is sitting past the mark."""
        total = Quantity.zero()
        for row in self.rows:
            total = total + row.old_quantity
        return total


@historical
def report(
    tx: Transaction, *, as_of: date, days: int = DEFAULT_DAYS, limit: int | None = None
) -> AgeByPlace:
    """Read the ledger and age each place's holdings against the day asked about."""
    offset = warehouse.offset_hours(tx)
    codes = {place.id: place.code for place in locations.list_locations(tx)}
    oldest: dict[str, int] = {}
    old: dict[str, int] = {}
    whole: dict[str, int] = {}
    for entry in stock.on_hand(tx, limit=limit):
        if entry.quantity.milli <= 0 or entry.location_id is None:
            continue
        received = entry.received_at
        age = (
            0 if received is None else max((as_of - day_of(received, offset_hours=offset)).days, 0)
        )
        place = codes.get(entry.location_id, entry.location_id)
        oldest[place] = max(oldest.get(place, 0), age)
        whole[place] = whole.get(place, 0) + entry.quantity.milli
        if age >= days:
            old[place] = old.get(place, 0) + entry.quantity.milli
    rows = [
        PlaceAge(
            place=place,
            oldest_days=age,
            old_quantity=Quantity(old.get(place, 0)),
            quantity=Quantity(whole[place]),
        )
        for place, age in oldest.items()
        if age >= days
    ]
    rows.sort(key=lambda row: (-row.oldest_days, row.place))
    return AgeByPlace(as_of=as_of, days=days, rows=rows)
