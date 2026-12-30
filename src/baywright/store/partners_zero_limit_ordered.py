"""
Customers limited to zero who still have orders in the book.

A limit of zero is a wall in front of new orders, and it does nothing to the ones already
written. So the customer keeps an order that will fail the exposure check at the next step,
and the failure reads like a limit being reached rather than a decision somebody made: the
salesperson sees a refusal, the warehouse sees work, and nobody sees that the account was
capped at nothing.

Every customer whose limit is zero and who has an order that has not shipped is listed, with
how many.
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
class ZeroLimitWithOrders:
    """One capped customer still in the book: its code, name and how many orders wait."""

    code: str
    name: str
    orders: int


def capped_with_orders(tx: Transaction) -> list[ZeroLimitWithOrders]:
    """Every customer limited to zero with an unshipped order, the most orders first."""
    support.check_page_size(MAX_ROWS)
    capped = {
        partner.id: partner
        for partner in partners.list_partners(tx, limit=MAX_ROWS)
        if partner.credit_limit is not None and partner.credit_limit.cents == 0
    }
    if not capped:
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
        ZeroLimitWithOrders(code=partner.code, name=partner.name, orders=counted[partner_id])
        for partner_id, partner in capped.items()
        if partner_id in counted
    ]
    return sorted(found, key=lambda row: (-row.orders, row.code))
