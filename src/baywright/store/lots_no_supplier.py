"""
Lots that arrived from nobody.

A lot is the unit a recall works on: the supplier says which delivery was bad, and the lot
says which stock that was. A lot with no supplier cannot be traced back at all, so a recall
has to guess, and the cost of guessing wrong is every unit of the item being pulled rather
than one delivery of it.

Only live lots are listed, because a lot already rejected or consumed is not what a recall
would look at.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import LotStatus
from baywright.store import items, lots, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class AnonymousLot:
    """One lot with no supplier: its code, the item it holds and when it arrived."""

    code: str
    sku: str
    received_at: str


def lots_without_supplier(tx: Transaction) -> list[AnonymousLot]:
    """Every live lot with no supplier recorded, by lot code."""
    support.check_page_size(MAX_ROWS)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    found = [
        AnonymousLot(
            code=lot.code,
            sku=skus.get(lot.item_id, lot.item_id),
            received_at=lot.received_at.isoformat(),
        )
        for lot in lots.list_lots(tx, status=LotStatus.AVAILABLE, limit=MAX_ROWS)
        if lot.supplier_id is None
    ]
    return sorted(found, key=lambda row: (row.code, row.sku))
