"""
Every document that names one item.

An item's own record says what it is. What it does not say is where it has been written
down: which deliveries brought it, which orders asked for it and which lots carry it. Those
are the records an audit asks for when a batch is questioned, and finding them means
searching three lists by hand.

Every document naming one item is listed, newest first, as the kind of document and its
number.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import items, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ItemDocument:
    """One document naming an item: what kind it is, its number and when it was written."""

    kind: str
    number: str
    at: str


def trace(tx: Transaction, *, sku: str) -> list[ItemDocument]:
    """Every document naming one item, newest first."""
    support.check_page_size(MAX_ROWS)
    item = items.require_by_sku(tx, sku)
    statement = (
        "SELECT 'receipt' AS kind, receipt.number AS number, receipt.created_at AS at "
        "FROM receipt JOIN receipt_line line ON line.receipt_id = receipt.id "
        "WHERE line.item_id = ? "
        "UNION ALL "
        "SELECT 'order', outbound_order.number, outbound_order.created_at "
        "FROM outbound_order JOIN order_line line ON line.order_id = outbound_order.id "
        "WHERE line.item_id = ? "
        "UNION ALL "
        "SELECT 'lot', lot.code, lot.created_at FROM lot WHERE lot.item_id = ? "
        "ORDER BY at DESC"
    )
    return [
        ItemDocument(kind=str(row["kind"]), number=str(row["number"]), at=str(row["at"]))
        for row in tx.query_all(statement, (item.id, item.id, item.id))
    ]
