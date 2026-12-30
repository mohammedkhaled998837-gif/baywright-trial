"""
Lots on hold that still hold stock.

A hold is the softer of the two stops: the lot stays available to nothing while somebody
decides whether the units are good. Unlike a rejection, a hold is meant to end, and the
stock behind it is usually still sellable, which is exactly why it is worth a list: a hold
nobody lifted is stock the warehouse paid for and cannot sell, and it does not appear in a
shortage because the ledger still counts it.

Every held lot with units on hand is listed, the one holding most first.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import LotStatus
from baywright.store import items, lots, stock, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class HeldStock:
    """One held lot still on the shelf: its code, the item and how much is waiting."""

    code: str
    sku: str
    quantity: Quantity


def lots_with_stock(tx: Transaction) -> list[HeldStock]:
    """Every held lot with units on hand, the most units first."""
    support.check_page_size(MAX_ROWS)
    held = {lot.id: lot for lot in lots.list_lots(tx, status=LotStatus.HOLD, limit=MAX_ROWS)}
    if not held:
        return []
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    totals: dict[str, int] = defaultdict(int)
    for row in stock.on_hand(tx, limit=MAX_ROWS):
        if row.lot_id is not None and row.lot_id in held:
            totals[row.lot_id] += row.quantity.milli
    found = [
        HeldStock(
            code=held[lot_id].code,
            sku=skus.get(held[lot_id].item_id, held[lot_id].item_id),
            quantity=Quantity(milli),
        )
        for lot_id, milli in totals.items()
        if milli > 0
    ]
    return sorted(found, key=lambda row: (-row.quantity.milli, row.code))
