"""
Items nobody gave a case size.

Units per case is what turns a pick into whole boxes: without it every order is picked as
singles, the warehouse opens a case to take one unit, and the leftover sits on a shelf as
loose stock nobody counted. It is also the number a supplier's price is quoted in, so a buyer
cannot compare two quotes without it.

Only active items are listed. An archived item is not picked, so its case size decides
nothing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import RecordStatus
from baywright.store import items, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class NoCaseSize:
    """One item with no case size: its SKU and what it is called."""

    sku: str
    name: str


def items_without_case_size(tx: Transaction) -> list[NoCaseSize]:
    """Every active item with no units per case, by SKU."""
    support.check_page_size(MAX_ROWS)
    found = [
        NoCaseSize(sku=item.sku, name=item.name)
        for item in items.list_items(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if item.units_per_case is None
    ]
    return sorted(found, key=lambda row: row.sku)
