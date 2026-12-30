"""
Customers on hold who still have orders in the book.

A credit hold stops new orders, and it does nothing to the ones already written. So a held
customer keeps an open order that will be refused at allocation, or worse, one that was
picked before the hold and ships anyway: the stock leaves the building for a customer
somebody decided to stop selling to, and nothing on the order page says the account is held.

Every held customer with an order that has not shipped is listed, with how many orders are
waiting.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import OrderStatus
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500

LIVE_STATES: Final[tuple[OrderStatus, ...]] = (
    OrderStatus.DRAFT,
    OrderStatus.OPEN,
    OrderStatus.PICKED,
)


@dataclass(frozen=True, slots=True)
class HeldWithOrders:
    """One held customer still in the book: its code, name and how many orders wait."""

    code: str
    name: str
    orders: int


def held_with_orders(tx: Transaction) -> list[HeldWithOrders]:
    """Every customer on hold with an unshipped order, the most orders first."""
    support.check_page_size(MAX_ROWS)
    held = {
        partner.id: partner
        for partner in partners.list_partners(tx, limit=MAX_ROWS)
        if partner.credit_hold_at is not None
    }
    if not held:
        return []
    statement = (
        "SELECT customer_id, COUNT(*) AS orders "
        "FROM outbound_order "
        "WHERE status IN (?, ?, ?) "
        "GROUP BY customer_id"
    )
    counted = {
        str(row["customer_id"]): int(row["orders"])
        for row in tx.query_all(statement, tuple(state.value for state in LIVE_STATES))
    }
    found = [
        HeldWithOrders(code=partner.code, name=partner.name, orders=counted[partner_id])
        for partner_id, partner in held.items()
        if partner_id in counted
    ]
    return sorted(found, key=lambda row: (-row.orders, row.code))
