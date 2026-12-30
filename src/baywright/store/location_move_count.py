"""
How many movements each place saw, and what part of the traffic that is.

A capacity page says how much a place holds; it does not say how often anybody walks to it. A
place with a thousand units that never moves is dead space near the door, and a place with forty
units that moves every day is the busiest aisle in the warehouse. The movements carry the place,
so the count is arithmetic over rows already on the record.

Only movements with a place count: a movement written without a location is a stock correction
and not a walk. The share is of the movements, so a place's traffic is visible against the
whole.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import locations, support

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class PlaceTraffic:
    """One place: how many movements went through it."""

    code: str
    moves: int


def by_location(tx: Transaction) -> list[tuple[PlaceTraffic, int]]:
    """Each place that saw a movement, the busiest first, with its part of the traffic."""
    support.check_page_size(MAX_ROWS)
    codes = {place.id: place.code for place in locations.list_locations(tx, limit=MAX_ROWS)}
    rows = tx.query_all(
        "SELECT location_id, COUNT(*) AS moves FROM stock_move "
        "WHERE location_id IS NOT NULL GROUP BY location_id "
        "ORDER BY moves DESC, location_id LIMIT ?",
        (MAX_ROWS,),
    )
    whole = sum(int(row["moves"]) for row in rows)
    found = [
        PlaceTraffic(
            code=codes.get(str(row["location_id"]), str(row["location_id"])),
            moves=int(row["moves"]),
        )
        for row in rows
    ]
    return [(row, _share_of(row.moves, whole)) for row in found]


def _share_of(part: int, whole: int) -> int:
    """A count's part of a whole in basis points, rounded the way money is rounded here."""
    if whole == 0:
        return 0
    return (
        Money(part)
        .scaled(numerator=BASIS_POINTS, denominator=whole, rounding=Rounding.HALF_UP)
        .cents
    )
