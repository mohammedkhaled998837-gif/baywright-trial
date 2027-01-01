"""
Items whose case size is one.

A case of one is not a case: it says every unit is its own box, so the pick is never
consolidated, the case count on a label means nothing, and a supplier quoting per case is
quoting per unit without saying so. It is what a field looks like when somebody filled it to
get past a form, and it is worth reading once because it changes every number downstream.

Every active item whose units per case is exactly one is listed.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.store.catalog_checks import ItemName as CaseOfOne
from baywright.store.catalog_checks import active_items


def items_with_case_of_one(tx: Transaction) -> list[CaseOfOne]:
    """Every active item whose units per case is one, by SKU."""
    return active_items(tx, lambda item: item.units_per_case == 1)
