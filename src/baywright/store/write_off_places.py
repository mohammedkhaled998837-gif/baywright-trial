"""
Where stock gets written off.

A write-off at one shelf is an accident. Write-offs that keep landing at the same shelf are
a place: a corner where pallets get knocked, a bay next to a leaking roof, a location whose
stock nobody can reach without moving something else. The reason on each write-off says why
one pallet went; the place says where the problem is.

Every location with write-offs against it is listed, with how many and how many units, the
most units first.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import support, write_off_log

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class WriteOffPlace:
    """One location with write-offs against it: the place, how many and how many units."""

    place: str
    write_offs: int
    quantity: Quantity


def by_place(tx: Transaction) -> list[WriteOffPlace]:
    """Every location stock was written off at, the most units first."""
    support.check_page_size(MAX_ROWS)
    units: dict[str, int] = defaultdict(int)
    counts: dict[str, int] = defaultdict(int)
    for entry in write_off_log.entries(tx):
        units[entry.place] += entry.quantity.milli
        counts[entry.place] += 1
    found = [
        WriteOffPlace(place=place, write_offs=counts[place], quantity=Quantity(milli))
        for place, milli in units.items()
    ]
    return sorted(found, key=lambda row: (-row.quantity.milli, row.place))
