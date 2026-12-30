"""
What part of the units on the shelves is sitting in each location.

A capacity page says how full a place is; it does not say what part of the warehouse's stock is
in it. A single bulk location holding half the units is a warehouse whose picking depends on one
aisle, and a book spread evenly over forty shelves is a warehouse of forty walks. The shelf
ledger carries the units and the place, so the share is arithmetic over rows that exist.

Units are summed across lots inside a location: what a place holds is the whole of it. A
location with nothing on it is not a row here, because a share of nothing is not a share.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import locations, stock

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class LocationUnits:
    """One place: the units sitting in it and the part of the warehouse's units that is."""

    code: str
    units: int


def by_location(tx: Transaction) -> list[tuple[LocationUnits, int]]:
    """Each place with stock, the one holding most units first, with its part of the units."""
    codes = {place.id: place.code for place in locations.list_locations(tx, limit=MAX_ROWS)}
    running: dict[str, int] = {}
    for location_id, on_hand in stock.by_location(tx, limit=MAX_ROWS).items():
        for entry in on_hand:
            units = entry.quantity.milli // 1000
            if units <= 0:
                continue
            running[location_id] = running.get(location_id, 0) + units
    whole = sum(running.values())
    found = [
        LocationUnits(code=codes.get(location_id, location_id), units=units)
        for location_id, units in running.items()
    ]
    ranked = sorted(found, key=lambda row: (-row.units, row.code))
    return [(row, _share_of(row.units, whole)) for row in ranked]


def _share_of(part: int, whole: int) -> int:
    """A part of a whole in basis points, rounded the way money is rounded here."""
    if whole == 0:
        return 0
    return (
        Money(part)
        .scaled(numerator=BASIS_POINTS, denominator=whole, rounding=Rounding.HALF_UP)
        .cents
    )
