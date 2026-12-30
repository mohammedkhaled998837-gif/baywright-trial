"""
Lots of a dated item that carry no expiry date.

An item with a shelf life is sold against a date, and a lot of it without one is stock nothing
can age: the expiry page cannot warn about it, a pick list sends it out whatever its age, and
a count cannot say whether it is still good. It happens when a lot is recorded by hand, when a
receipt was posted without the dates the supplier sent, and when an import wrote lots from a
file with no date column.

Only lots that are still live are listed, and only where the item itself has a shelf life: a
lot of a can needs no date, so an undated one is not a problem.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import LotStatus
from baywright.store import items, lots, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class UndatedLot:
    """One lot with no expiry: its code, the item it holds and when it arrived."""

    code: str
    sku: str
    received_at: str


def lots_without_expiry(tx: Transaction) -> list[UndatedLot]:
    """Every live lot of a dated item with no expiry date, by lot code."""
    support.check_page_size(MAX_ROWS)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    dated = {
        item.id for item in items.list_items(tx, limit=MAX_ROWS) if item.shelf_life_days is not None
    }
    found = [
        UndatedLot(
            code=lot.code,
            sku=skus.get(lot.item_id, lot.item_id),
            received_at=lot.received_at.isoformat(),
        )
        for lot in lots.list_lots(tx, status=LotStatus.AVAILABLE, limit=MAX_ROWS)
        if lot.expires_at is None and lot.item_id in dated
    ]
    return sorted(found, key=lambda row: (row.code, row.sku))
