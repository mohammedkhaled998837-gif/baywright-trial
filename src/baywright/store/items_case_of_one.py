"""
Items whose case size is one.

A case of one is not a case: it says every unit is its own box, so the pick is never
consolidated, the case count on a label means nothing, and a supplier quoting per case is
quoting per unit without saying so. It is what a field looks like when somebody filled it to
get past a form, and it is worth reading once because it changes every number downstream.

Every active item whose units per case is exactly one is listed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import RecordStatus
from baywright.store import items, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CaseOfOne:
    """One item whose case size is one: its SKU and what it is called."""

    sku: str
    name: str


def items_with_case_of_one(tx: Transaction) -> list[CaseOfOne]:
    """Every active item whose units per case is one, by SKU."""
    support.check_page_size(MAX_ROWS)
    found = [
        CaseOfOne(sku=item.sku, name=item.name)
        for item in items.list_items(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if item.units_per_case == 1
    ]
    return sorted(found, key=lambda row: row.sku)
