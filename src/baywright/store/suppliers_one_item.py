"""
Suppliers that ever delivered one item.

A supplier that only ever brought one item is a relationship held together by a single line:
there is no second product to fall back on when that one goes out of stock, no reason to
negotiate, and no way to spread a late delivery across a range. It is often right for a
specialist, which is why the list is worth reading rather than acting on.

Every live supplier whose receipts name exactly one item is listed, with that item's SKU.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import items, partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SingleItemSupplier:
    """One supplier that delivered one item: its code, name and the only item it brings."""

    code: str
    name: str
    sku: str


def suppliers_with_one_item(tx: Transaction) -> list[SingleItemSupplier]:
    """Every live supplier whose receipts name exactly one item, by code."""
    support.check_page_size(MAX_ROWS)
    statement = (
        "SELECT receipt.supplier_id AS supplier_id, MIN(line.item_id) AS item_id "
        "FROM receipt JOIN receipt_line line ON line.receipt_id = receipt.id "
        "GROUP BY receipt.supplier_id HAVING COUNT(DISTINCT line.item_id) = 1"
    )
    single = {str(row["supplier_id"]): str(row["item_id"]) for row in tx.query_all(statement)}
    if not single:
        return []
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    found = [
        SingleItemSupplier(
            code=partner.code,
            name=partner.name,
            sku=skus.get(single[partner.id], single[partner.id]),
        )
        for partner in partners.list_partners(tx, limit=MAX_ROWS)
        if partner.id in single
    ]
    return sorted(found, key=lambda row: row.code)
