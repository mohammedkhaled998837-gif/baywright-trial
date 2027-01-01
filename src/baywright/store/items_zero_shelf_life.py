"""
Items with a shelf life of no days.

A shelf life of zero days says the item expires the day it arrives, which is never what
anybody means: it is what a blank looks like once somebody typed a number into it. The
effect is real, because a lot of that item is expired from the moment it is received, so the
expiry page fills with it and allocation stops taking it on the day it lands.

Every active item whose shelf life is zero days is listed, so the zeros can be corrected or
the item moved to no shelf life at all.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.store.catalog_checks import ItemName as ZeroShelfLife
from baywright.store.catalog_checks import active_items


def items_with_zero_shelf_life(tx: Transaction) -> list[ZeroShelfLife]:
    """Every active item with a shelf life of zero days, by SKU."""
    return active_items(tx, lambda item: item.shelf_life_days == 0)
