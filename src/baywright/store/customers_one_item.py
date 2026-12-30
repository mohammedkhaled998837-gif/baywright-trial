"""
Customers that ever ordered one item.

A customer who has only ever bought one product is a customer the catalogue has not reached:
the second sale is always cheaper than the first, and a buyer with one item on their account
has no reason to stay when that item is out of stock. It is also the shape of an account
somebody opened for a single job and never followed up.

Every live customer whose orders name exactly one item is listed, with that item's SKU.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import items, partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SingleItemCustomer:
    """One customer that ordered one item: its code, name and the only item bought."""

    code: str
    name: str
    sku: str


def customers_with_one_item(tx: Transaction) -> list[SingleItemCustomer]:
    """Every live customer whose orders name exactly one item, by code."""
    support.check_page_size(MAX_ROWS)
    statement = (
        "SELECT outbound_order.customer_id AS customer_id, MIN(line.item_id) AS item_id "
        "FROM outbound_order JOIN order_line line ON line.order_id = outbound_order.id "
        "GROUP BY outbound_order.customer_id HAVING COUNT(DISTINCT line.item_id) = 1"
    )
    single = {str(row["customer_id"]): str(row["item_id"]) for row in tx.query_all(statement)}
    if not single:
        return []
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    found = [
        SingleItemCustomer(
            code=partner.code,
            name=partner.name,
            sku=skus.get(single[partner.id], single[partner.id]),
        )
        for partner in partners.list_partners(tx, limit=MAX_ROWS)
        if partner.id in single
    ]
    return sorted(found, key=lambda row: row.code)
