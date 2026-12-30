"""
Items sold without a shelf life.

An item with no shelf life is stock that never expires on paper: a lot of it is never held to
a date, the expiry page cannot warn about it, and a pick list will send out the oldest unit
without knowing whether it is still good. It is right for a can and wrong for a yoghurt, so
the list is worth reading once rather than fixing in bulk.

Only active items are listed, because an archived item's shelf life no longer steers anything.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import RecordStatus
from baywright.store import items, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class NoShelfLife:
    """One item with no shelf life: its SKU and what it is called."""

    sku: str
    name: str


def items_without_shelf_life(tx: Transaction) -> list[NoShelfLife]:
    """Every active item with no shelf life, by SKU."""
    support.check_page_size(MAX_ROWS)
    found = [
        NoShelfLife(sku=item.sku, name=item.name)
        for item in items.list_items(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if item.shelf_life_days is None
    ]
    return sorted(found, key=lambda row: row.sku)
