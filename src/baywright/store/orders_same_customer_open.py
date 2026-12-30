"""
Customers with more than one order waiting.

Two open orders for one customer is two picks, two walks and two deliveries where one would
do. It is sometimes what the customer asked for, and it is often what happens when the
second order is taken because the first was not looked up, so the list is worth reading
before the wave is built.

Every customer with two or more orders that have not shipped is listed, with the order
numbers.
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
class CustomerWithOrders:
    """One customer with several orders waiting: its code, how many and which ones."""

    code: str
    orders: int
    numbers: str


def customers_with_several_orders(tx: Transaction) -> list[CustomerWithOrders]:
    """Every customer with two or more unshipped orders, the most orders first."""
    support.check_page_size(MAX_ROWS)
    statement = (
        "SELECT customer_id, COUNT(*) AS orders, GROUP_CONCAT(number) AS numbers "
        "FROM outbound_order "
        "WHERE status IN (?, ?, ?) "
        "GROUP BY customer_id "
        "HAVING COUNT(*) > 1"
    )
    rows = tx.query_all(statement, tuple(state.value for state in LIVE_STATES))
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    found = [
        CustomerWithOrders(
            code=codes.get(str(row["customer_id"]), str(row["customer_id"])),
            orders=int(row["orders"]),
            numbers=", ".join(sorted(str(row["numbers"]).split(","))),
        )
        for row in rows
    ]
    return sorted(found, key=lambda row: (-row.orders, row.code))
