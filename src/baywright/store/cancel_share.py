"""
Which customers keep cancelling their orders.

Every warehouse has customers whose orders are placed and then taken back: the forecast
changed, the budget moved, somebody ordered twice. One cancellation is a Tuesday; a share of
a customer's orders is a pattern, and it costs the picks that were planned, the stock that
was reserved and the slot in the run.

The share is counted in orders rather than in value, because a cancelled order costs the
same walk whatever it was worth. Only customers with at least one cancellation are listed,
the worst share first.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import OrderStatus
from baywright.store import orders, partners

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CustomerCancels:
    """One customer: how many orders they placed and how many they took back."""

    customer: str
    orders: int
    cancelled: int

    @property
    def share(self) -> int:
        """The cancelled share as whole percent of the orders placed."""
        return (self.cancelled * 100) // self.orders


@dataclass(frozen=True, slots=True)
class CancelShare:
    """Every customer who cancelled, the worst share first."""

    rows: list[CustomerCancels]

    @property
    def orders(self) -> int:
        """How many orders the listed customers placed."""
        return sum(row.orders for row in self.rows)

    @property
    def cancelled(self) -> int:
        """How many of them were cancelled."""
        return sum(row.cancelled for row in self.rows)


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> CancelShare:
    """Add the cancelled orders up by the customer who placed them."""
    codes = {partner.id: partner.code for partner in partners.list_partners(tx, limit=limit)}
    counted: dict[str, list[int]] = {}
    for order in orders.list_orders(tx, limit=limit):
        customer = codes.get(order.customer_id, order.customer_id)
        bucket = counted.setdefault(customer, [0, 0])
        bucket[0] += 1
        if order.status is OrderStatus.CANCELLED:
            bucket[1] += 1
    rows = [
        CustomerCancels(customer=customer, orders=placed, cancelled=cancelled)
        for customer, (placed, cancelled) in counted.items()
        if cancelled > 0
    ]
    rows.sort(key=lambda row: (-row.share, -row.cancelled, row.customer))
    return CancelShare(rows=rows)
