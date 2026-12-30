"""
How many of the warehouse's places are actually holding stock, and what part that is.

A capacity page says how full the places are; it does not say how many places are in use at all.
A warehouse with forty places and six in use is a warehouse paying for thirty-four shelves it
does not need, and one with forty places and thirty-eight in use has no room for the next
customer. The places are on the record and so is the stock, so the count is arithmetic over
both.

A place counts as in use when a unit of something sits in it, whatever the lot. A place holding
only empty lots is not in use, because nothing can be picked from it.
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
class Occupancy:
    """The warehouse's places: how many there are and how many hold something."""

    places: int
    in_use: int

    @property
    def share_basis_points(self) -> int:
        """The places in use as a part of the places there are."""
        if self.places == 0:
            return 0
        return (
            Money(self.in_use)
            .scaled(numerator=BASIS_POINTS, denominator=self.places, rounding=Rounding.HALF_UP)
            .cents
        )


def summary(tx: Transaction) -> Occupancy:
    """How many places the warehouse has, and how many of them hold stock."""
    places = len(locations.list_locations(tx, limit=MAX_ROWS))
    in_use = 0
    for on_hand in stock.by_location(tx, limit=MAX_ROWS).values():
        if any(entry.quantity.milli // 1000 > 0 for entry in on_hand):
            in_use += 1
    return Occupancy(places=places, in_use=in_use)
