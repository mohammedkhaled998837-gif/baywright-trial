"""Stock of items nobody may sell: blocked or archived items still on the shelf.

Blocking an item stops it being ordered. It does not take it off the shelf, and nothing about
the stock page changes: the quantity is still there, still occupying a location, still counted
in every total. That stock is money the warehouse is holding and cannot turn into a sale, and
the only way to find it today is to read the item list beside the stock list and compare them
by hand.

So this does the comparison: every blocked or archived item that still holds stock, how much,
and where it sits. The item's status is the reason it cannot move; the page states it rather
than guessing whether it will come back.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import RecordStatus
from baywright.store import items as item_store
from baywright.store import stock

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class BlockedStock:
    """One item that may not be sold and the stock of it that is still here."""

    sku: str
    name: str
    status: str
    quantity: Quantity
    locations: int


def report(tx: Transaction) -> list[BlockedStock]:
    """Every blocked or archived item holding stock, the most stock first."""
    held: dict[str, int] = {}
    places: dict[str, int] = {}
    for entry in stock.on_hand(tx, limit=MAX_ROWS):
        held[entry.item_id] = held.get(entry.item_id, 0) + entry.quantity.milli
        if entry.location_id is not None:
            places[entry.item_id] = places.get(entry.item_id, 0) + 1
    found: list[BlockedStock] = []
    for item in item_store.list_items(tx, limit=MAX_ROWS):
        if item.status is RecordStatus.ACTIVE:
            continue
        quantity = held.get(item.id, 0)
        if quantity <= 0:
            continue
        found.append(
            BlockedStock(
                sku=item.sku,
                name=item.name,
                status=item.status.value,
                quantity=Quantity(quantity),
                locations=places.get(item.id, 0),
            )
        )
    return sorted(found, key=lambda row: (-row.quantity.milli, row.sku))
