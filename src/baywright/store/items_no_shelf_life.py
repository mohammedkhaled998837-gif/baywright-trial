"""
Items sold without a shelf life.

An item with no shelf life is stock that never expires on paper: a lot of it is never held to
a date, the expiry page cannot warn about it, and a pick list will send out the oldest unit
without knowing whether it is still good. It is right for a can and wrong for a yoghurt, so
the list is worth reading once rather than fixing in bulk.

Only active items are listed, because an archived item's shelf life no longer steers anything.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.store.catalog_checks import ItemName as NoShelfLife
from baywright.store.catalog_checks import active_items


def items_without_shelf_life(tx: Transaction) -> list[NoShelfLife]:
    """Every active item with no shelf life, by SKU."""
    return active_items(tx, lambda item: item.shelf_life_days is None)
