"""
Which places stock moves between, added up.

One transfer says a pallet moved. A hundred say the layout is wrong: stock that keeps going
from a bulk shelf to a pick face and back is stock that was stored in the wrong place, and a
slot that keeps receiving from everywhere is a slot somebody else needs. The pairs are what
make that visible.

Every pair of locations is listed with how many transfers went between them and how many
units, the busiest pair first.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import support, transfer_log

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class TransferPair:
    """One pair of places: how many transfers went between them and how many units."""

    source: str
    target: str
    moves: int
    quantity: Quantity


def pairs(tx: Transaction) -> list[TransferPair]:
    """Every pair of locations with transfers between them, the busiest first."""
    support.check_page_size(MAX_ROWS)
    moves: dict[tuple[str, str], int] = defaultdict(int)
    units: dict[tuple[str, str], int] = defaultdict(int)
    for entry in transfer_log.entries(tx):
        key = (entry.source, entry.target)
        moves[key] += 1
        units[key] += entry.quantity.milli
    found = [
        TransferPair(
            source=source,
            target=target,
            moves=count,
            quantity=Quantity(units[(source, target)]),
        )
        for (source, target), count in moves.items()
    ]
    return sorted(found, key=lambda row: (-row.moves, row.source, row.target))
