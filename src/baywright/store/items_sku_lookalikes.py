"""
SKUs that read the same but are stored apart.

Two SKUs that differ only in case or in a stray space are two items to the database and one
item to everybody reading a pick list: a scan of one does not find the other, an order for one
leaves the stock of the other on the shelf, and a count reconciles neither. It is how a second
catalogue entry appears when whoever added it could not find the first.

SKUs are compared trimmed, with spaces collapsed and case folded. The stored spelling of each
one is kept on the row, because the point of the page is to show which two spellings exist.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import RecordStatus
from baywright.store import items, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class LookalikeSku:
    """One SKU shape held by more than one item: the shape and the spellings that share it."""

    shape: str
    skus: tuple[str, ...]


def _fold(sku: str) -> str:
    """The form two SKUs are compared in: trimmed, spaces collapsed, case folded."""
    return " ".join(sku.split()).casefold()


def lookalikes(tx: Transaction) -> list[LookalikeSku]:
    """Every SKU shape shared by two or more active items, by shape."""
    support.check_page_size(MAX_ROWS)
    grouped: dict[str, list[str]] = defaultdict(list)
    for item in items.list_items(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS):
        grouped[_fold(item.sku)].append(item.sku)
    found = [
        LookalikeSku(shape=shape, skus=tuple(sorted(skus)))
        for shape, skus in grouped.items()
        if len(skus) > 1
    ]
    return sorted(found, key=lambda row: row.shape)
