"""How many orders arrived each month, and what state most of them ended up in.

An order page says what is waiting now; it does not say how much work arrived in a month or whether
that work is moving. A month whose orders mostly ended up shipped is a month that was staffed
rightly, and a month whose orders are mostly still open is a backlog that will be felt in the next
month's picking. The orders carry the day they were created and the state they are in, so both
numbers are arithmetic over rows already on the record.

The month is the month the order was created in, which is when the work arrived, not the month it
was shipped.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import orders

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class OrderMonth:
    """One month of orders: how many arrived and what state most of them are in."""

    month: str
    orders: int
    top_status: str
    top_count: int

    @property
    def top_share_basis_points(self) -> int:
        """The most common state as a part of the orders that month."""
        if self.orders == 0:
            return 0
        return (
            Money(self.top_count)
            .scaled(numerator=BASIS_POINTS, denominator=self.orders, rounding=Rounding.HALF_UP)
            .cents
        )


def by_month(tx: Transaction) -> list[OrderMonth]:
    """Every month with an order in it, oldest month first."""
    running: dict[str, dict[str, int]] = {}
    for order in orders.list_orders(tx, limit=MAX_ROWS):
        month = f"{order.created_at.year:04d}-{order.created_at.month:02d}"
        counts = running.setdefault(month, {})
        status = order.status.value
        counts[status] = counts.get(status, 0) + 1
    found: list[OrderMonth] = []
    for month, counts in sorted(running.items()):
        top_status = min(counts, key=lambda status: (-counts[status], status))
        found.append(
            OrderMonth(
                month=month,
                orders=sum(counts.values()),
                top_status=top_status,
                top_count=counts[top_status],
            )
        )
    return found
