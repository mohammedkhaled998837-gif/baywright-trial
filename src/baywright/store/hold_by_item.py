"""
Which items are the ones standing under a hold.

The reasons page says why stock keeps stopping and the place page says where it is standing;
this one says what it is. A buyer reads it as the list of things not to order again this
month, and a seller reads it as the list of lines to take off the shelf talk.

Held stock that is in no place still counts here, because an item that cannot be sold is an
item that cannot be sold wherever the pallet happens to be.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import LotStatus
from baywright.store import items, lots, stock

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ItemHold:
    """One item: how many held lots it has and how much stock stands under them."""

    sku: str
    lots: int
    quantity: Quantity


@dataclass(frozen=True, slots=True)
class HoldByItem:
    """Every item with stock under a hold, the most stock first."""

    items: list[ItemHold]

    @property
    def lots(self) -> int:
        """How many held lots hold stock."""
        return sum(item.lots for item in self.items)

    @property
    def quantity(self) -> Quantity:
        """How much stock cannot be sold."""
        total = Quantity.zero()
        for item in self.items:
            total = total + item.quantity
        return total


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> HoldByItem:
    """Add the held stock up by the item it is."""
    skus = {item.id: item.sku for item in items.list_items(tx, limit=limit)}
    counted: dict[str, tuple[int, int]] = {}
    for lot in lots.list_lots(tx, limit=limit):
        if lot.status is not LotStatus.HOLD:
            continue
        quantity = sum(
            entry.quantity.milli for entry in stock.on_hand(tx, lot_id=lot.id, limit=limit)
        )
        if quantity <= 0:
            continue
        sku = skus.get(lot.item_id, lot.item_id)
        held, total = counted.get(sku, (0, 0))
        counted[sku] = (held + 1, total + quantity)
    rows = [
        ItemHold(sku=sku, lots=held, quantity=Quantity(total))
        for sku, (held, total) in counted.items()
    ]
    rows.sort(key=lambda row: (-row.quantity.milli, row.sku))
    return HoldByItem(items=rows)
