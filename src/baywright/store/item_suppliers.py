"""
Which suppliers an item has actually come from.

A catalogue line says nothing about sourcing: the item exists, and the deliveries behind it
may all be from one company or from four. One supplier is a single point of failure that no
stock level shows, because the stock on the shelf looks the same whichever lorry brought it.

Only what arrived is counted, in lots, because a supplier who has never sent the item is not
a second source however often they are asked to quote.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import items, lots, partners

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ItemSources:
    """One item: how many suppliers sent it and what the largest one's part was."""

    sku: str
    suppliers: int
    lots: int
    largest: int


@dataclass(frozen=True, slots=True)
class ItemSupplierMix:
    """Every item that arrived from somewhere, the most single-sourced first."""

    rows: list[ItemSources]

    @property
    def single(self) -> int:
        """How many items have only ever come from one supplier."""
        return sum(1 for row in self.rows if row.suppliers == 1)


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> ItemSupplierMix:
    """Add the lots up by item and supplier, and count the sources behind each item."""
    skus = {item.id: item.sku for item in items.list_items(tx, limit=limit)}
    codes = {partner.id: partner.code for partner in partners.list_partners(tx, limit=limit)}
    per_item: dict[str, dict[str, int]] = {}
    for lot in lots.list_lots(tx, limit=limit):
        if lot.supplier_id is None:
            continue
        sku = skus.get(lot.item_id, lot.item_id)
        supplier = codes.get(lot.supplier_id, lot.supplier_id)
        bucket = per_item.setdefault(sku, {})
        bucket[supplier] = bucket.get(supplier, 0) + 1
    rows = [
        ItemSources(
            sku=sku,
            suppliers=len(bucket),
            lots=sum(bucket.values()),
            largest=max(bucket.values()),
        )
        for sku, bucket in per_item.items()
    ]
    rows.sort(key=lambda row: (row.suppliers, -row.lots, row.sku))
    return ItemSupplierMix(rows=rows)
