"""Items that share a name.

Two SKUs with one name is a pick waiting to go wrong: whoever reads an order, a shelf label or a
count sheet has nothing to tell them apart, so the wrong one gets picked and the difference only
shows up in a stock count weeks later. It is also how a catalogue grows a second entry for an item
it already had.

Names are compared after trimming and folding case, because "Milk 1L" and "milk 1l " are the same
item to everyone except the database.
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
class SharedName:
    """One name held by more than one item: the name and the SKUs that share it."""

    name: str
    skus: tuple[str, ...]


def _fold(name: str) -> str:
    """The form two names are compared in: trimmed, spaces collapsed, case folded."""
    return " ".join(name.split()).casefold()


def names(tx: Transaction) -> list[SharedName]:
    """Every name shared by two or more active items, by name."""
    support.check_page_size(MAX_ROWS)
    grouped: dict[str, list[str]] = defaultdict(list)
    labels: dict[str, str] = {}
    for item in items.list_items(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS):
        key = _fold(item.name)
        grouped[key].append(item.sku)
        labels.setdefault(key, " ".join(item.name.split()))
    found = [
        SharedName(name=labels[key], skus=tuple(sorted(skus)))
        for key, skus in grouped.items()
        if len(skus) > 1
    ]
    return sorted(found, key=lambda row: row.name.casefold())
