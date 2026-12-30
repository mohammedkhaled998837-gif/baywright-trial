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

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import RecordStatus
from baywright.store import items, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ZeroShelfLife:
    """One item that expires the day it arrives: its SKU and what it is called."""

    sku: str
    name: str


def items_with_zero_shelf_life(tx: Transaction) -> list[ZeroShelfLife]:
    """Every active item with a shelf life of zero days, by SKU."""
    support.check_page_size(MAX_ROWS)
    found = [
        ZeroShelfLife(sku=item.sku, name=item.name)
        for item in items.list_items(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if item.shelf_life_days == 0
    ]
    return sorted(found, key=lambda row: row.sku)
