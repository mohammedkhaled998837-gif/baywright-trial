"""What part of the units on the shelves belongs to each item.

A stock page says how many units are on hand and where; it does not say whether the warehouse is
holding a hundred items of a hundred kinds or a hundred items of three. The second is a warehouse
whose space is decided by three suppliers and whose picking is three walks, and the first is a
warehouse of one-line picks. The units are on the shelf ledger already, so the share is arithmetic
over rows that exist.

Units are summed across locations and lots: what an item occupies is the whole of it, wherever it
sits. A shelf with nothing on it is not a row here, because a share of nothing is not a share.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import items, stock

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class ItemShare:
    """One item: the units of it on the shelves and the part of the whole that is."""

    sku: str
    units: int


def by_item(tx: Transaction) -> list[tuple[ItemShare, int]]:
    """Each item with stock, the one holding most units first, with its part of the units."""
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    running: dict[str, int] = {}
    for on_hand in stock.by_location(tx, limit=MAX_ROWS).values():
        for entry in on_hand:
            units = entry.quantity.milli // 1000
            if units <= 0:
                continue
            running[entry.item_id] = running.get(entry.item_id, 0) + units
    whole = sum(running.values())
    found = [
        ItemShare(sku=skus.get(item_id, item_id), units=units) for item_id, units in running.items()
    ]
    ranked = sorted(found, key=lambda row: (-row.units, row.sku))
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
