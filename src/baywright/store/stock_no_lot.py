"""
Units on a shelf that belong to no lot.

A lot is how the warehouse knows when stock expires, which receipt brought it in and which
supplier to argue with. Stock with no lot is stock nobody can trace: it cannot be picked first
by expiry, it cannot be recalled, and a count that disagrees with it has nothing to check
against. The shelf ledger records the lot on every row, so the rows without one are a read of
what is already there.

Only rows with units are listed. A row for a lot-less item with nothing on it is not stock, and
it is not a problem.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import items, stock, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class LotlessStock:
    """One item with units on a shelf and no lot to trace them by."""

    sku: str
    units: int
    places: int


def rows(tx: Transaction) -> list[LotlessStock]:
    """Every item holding lot-less stock, the most units first."""
    support.check_page_size(MAX_ROWS)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    running: dict[str, list[int]] = {}
    for on_hand in stock.by_location(tx, limit=MAX_ROWS).values():
        for entry in on_hand:
            units = entry.quantity.milli // 1000
            if units <= 0 or entry.lot_id is not None:
                continue
            row = running.setdefault(entry.item_id, [0, 0])
            row[0] += units
            row[1] += 1
    found = [
        LotlessStock(sku=skus.get(item_id, item_id), units=counts[0], places=counts[1])
        for item_id, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.units, row.sku))
