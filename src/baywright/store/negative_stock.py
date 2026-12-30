"""
Items the shelf ledger says are holding less than nothing.

Negative stock is never real: nothing can be picked that was not there, so a negative balance
means a movement was written against the wrong lot, a receipt was never posted, or a shipment
went out before its stock arrived. It is the first thing to look at when a count disagrees with
the ledger, and it is invisible in a stock total that nets it against the shelves that are
right.

Only items with a negative balance are listed, the most negative first, with the places holding
them. A zero balance is not negative: it is an item that is simply out.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import items, stock

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class NegativeItem:
    """One item the ledger says is negative, and how far below nothing it is."""

    sku: str
    units: int
    places: int


def items_below_zero(tx: Transaction) -> list[NegativeItem]:
    """Every item with a negative balance, the most negative first."""
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    running: dict[str, list[int]] = {}
    for on_hand in stock.by_location(tx, limit=MAX_ROWS).values():
        for entry in on_hand:
            held = entry.quantity.milli // 1000
            row = running.setdefault(entry.item_id, [0, 0])
            row[0] += held
            if held != 0:
                row[1] += 1
    found = [
        NegativeItem(sku=skus.get(item_id, item_id), units=counts[0], places=counts[1])
        for item_id, counts in running.items()
        if counts[0] < 0
    ]
    return sorted(found, key=lambda row: (row.units, row.sku))
