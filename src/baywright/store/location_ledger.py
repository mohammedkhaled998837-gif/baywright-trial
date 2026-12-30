"""
Every movement in and out of one location.

A location's history answers what a count cannot: how the shelf came to hold what it holds.
Stock arriving from a receipt, leaving on a pick, moving between places and being written
off at a count all pass through the same table, and none of them is readable for one place:
the item ledger is per item and the stock page is a snapshot.

Every move of one location is listed oldest first with the running quantity for that place,
so a count variance can be walked back to the movement that caused it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import locations, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class LocationMove:
    """One move in or out of a place: when, what kind, how much, and the balance after it."""

    at: str
    kind: str
    quantity: Quantity
    balance_after: Quantity


def ledger(tx: Transaction, *, code: str) -> list[LocationMove]:
    """Every move of one location, oldest first, with the running quantity for that place."""
    support.check_page_size(MAX_ROWS)
    place = locations.require_by_code(tx, code)
    statement = (
        "SELECT occurred_at, kind, quantity_milli FROM stock_move "
        "WHERE location_id = ? ORDER BY occurred_at, id"
    )
    running = 0
    found: list[LocationMove] = []
    for row in tx.query_all(statement, (place.id,)):
        quantity = int(row["quantity_milli"])
        running += quantity
        found.append(
            LocationMove(
                at=str(row["occurred_at"]),
                kind=str(row["kind"]),
                quantity=Quantity(quantity),
                balance_after=Quantity(running),
            )
        )
    return found
