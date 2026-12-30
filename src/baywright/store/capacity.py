"""The locations that are nearly full, and what is nearly full of them.

Occupancy answers "how full is the warehouse". This answers the question somebody acts on:
which locations have no room left for the next delivery, so putaway has somewhere to go before
the lorry arrives. A location at its capacity is not a problem until a pallet needs it, and by
then the answer is a hand-written note on the door.

The share is computed from the ledger's own quantity against the capacity recorded on the
location, so it cannot disagree with the occupancy page. A location holding more than it should
reports its real fill rather than a capped one: over-full is a fact worth seeing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import reports

DEFAULT_THRESHOLD: Final[float] = 0.9


@dataclass(frozen=True, slots=True)
class FullLocation:
    """One location and how much of its capacity is taken."""

    code: str
    kind: str
    capacity: Quantity
    used: Quantity
    share: float
    free: Quantity


def report(tx: Transaction, *, threshold: float = DEFAULT_THRESHOLD) -> list[FullLocation]:
    """Every location at or above the threshold, the fullest first."""
    found: list[FullLocation] = []
    for place in reports.occupancy(tx):
        if place.capacity.is_zero():
            continue
        share = place.used.milli / place.capacity.milli
        if share < threshold:
            continue
        free = Quantity(max(place.capacity.milli - place.used.milli, 0))
        found.append(
            FullLocation(
                code=place.code,
                kind=place.kind,
                capacity=place.capacity,
                used=place.used,
                share=share,
                free=free,
            )
        )
    return sorted(found, key=lambda row: (-row.share, row.code))
