"""How many locations one item is spread across, and what that costs in picking.

Stock in one place is a short walk; the same stock in six places is six walks, and every pick
list pays for it. The number that matters is not how much is held but how many shelves it is
held on, and no stock page shows it: a quantity total hides the difference between a tidy item
and one that has been put away wherever there was room.

So this counts the locations per item, with the quantity in each, and lists the most scattered
first. It reads the same stock ledger the on-hand page does, so the quantities agree with it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items as item_store
from baywright.store import stock

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SpreadItem:
    """One item and the shelves it is scattered over."""

    sku: str
    name: str
    locations: int
    on_hand: Quantity
    smallest: Quantity

    @property
    def scattered(self) -> bool:
        """Whether this item is held in more than one place."""
        return self.locations > 1


def report(tx: Transaction) -> list[SpreadItem]:
    """Every item holding stock, the most scattered first."""
    places: dict[str, list[int]] = {}
    for entry in stock.on_hand(tx, limit=MAX_ROWS):
        if entry.location_id is None:
            continue
        places.setdefault(entry.item_id, []).append(entry.quantity.milli)
    found: list[SpreadItem] = []
    for item in item_store.list_items(tx, limit=MAX_ROWS):
        held = places.get(item.id)
        if not held:
            continue
        found.append(
            SpreadItem(
                sku=item.sku,
                name=item.name,
                locations=len(held),
                on_hand=Quantity(sum(held)),
                smallest=Quantity(min(held)),
            )
        )
    return sorted(found, key=lambda row: (-row.locations, -row.on_hand.milli, row.sku))
