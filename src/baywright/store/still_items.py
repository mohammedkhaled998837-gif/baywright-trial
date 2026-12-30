"""
Items that are holding stock and have never moved.

An item that arrived and has not moved since is stock somebody bought and cannot sell: it is
occupying a place, it is counted at every count, and it is invisible in a movement report
because it has no movements. The shelf ledger says what is on hand and the movement ledger says
what has been touched, so the items in the first and not the second are a difference of two
reads.

Only items with units on hand are listed: an item with nothing on it and nothing moving is
simply an item nobody stocks. The days are counted from the receipt that brought it in, which is
the day the warehouse started paying for the space.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import items, stock, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class StillItem:
    """One item that has never moved: how many units it holds and where."""

    sku: str
    units: int
    places: int


def never_moved(tx: Transaction) -> list[StillItem]:
    """Every item holding stock with no movement against it, the most units first."""
    support.check_page_size(MAX_ROWS)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    moved = {str(row["item_id"]) for row in tx.query_all("SELECT DISTINCT item_id FROM stock_move")}
    running: dict[str, list[int]] = {}
    for on_hand in stock.by_location(tx, limit=MAX_ROWS).values():
        for entry in on_hand:
            units = entry.quantity.milli // 1000
            if units <= 0:
                continue
            row = running.setdefault(entry.item_id, [0, 0])
            row[0] += units
            row[1] += 1
    found = [
        StillItem(sku=skus.get(item_id, item_id), units=counts[0], places=counts[1])
        for item_id, counts in running.items()
        if item_id not in moved
    ]
    return sorted(found, key=lambda row: (-row.units, row.sku))
