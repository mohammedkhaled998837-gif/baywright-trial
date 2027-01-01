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

from baywright.db.connection import Transaction
from baywright.store.catalog_checks import ItemName as NoCaseSize
from baywright.store.catalog_checks import active_items


def items_without_case_size(tx: Transaction) -> list[NoCaseSize]:
    """Every active item with no units per case, by SKU."""
    return active_items(tx, lambda item: item.units_per_case is None)
