"""How many different items a customer buys, and what that says about the picking.

An order of one item is a pick and a pallet; an order of twenty is a walk with twenty stops. The
two can carry the same value, and the warehouse feels them differently, so the number worth
having per customer is the size of the basket - how many distinct items a typical order holds.

This counts the distinct items per customer inside a window, the biggest baskets first, with how
many orders they were spread over. It reads the order lines, which are the demand, not the
shipments, which are the answer.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole
from baywright.store import orders, partners, warehouse

MAX_ROWS: Final[int] = 500

DEFAULT_WINDOW_DAYS: Final[int] = 90


@dataclass(frozen=True, slots=True)
class CustomerBasket:
    """One customer's baskets: how many items, over how many orders."""

    customer: str
    name: str
    items: int
    orders: int

    @property
    def per_order(self) -> float:
        """How many different items a typical order holds."""
        if self.orders == 0:
            return 0.0
        return self.items / self.orders


def report(
    tx: Transaction, *, as_of: date, window_days: int = DEFAULT_WINDOW_DAYS
) -> list[CustomerBasket]:
    """Every customer who ordered inside the window, the biggest baskets first."""
    offset = warehouse.offset_hours(tx)
    since = as_of.toordinal() - window_days
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    items: dict[str, set[str]] = {}
    counts: dict[str, int] = {}
    for order in orders.list_orders(tx, limit=MAX_ROWS):
        if day_of(order.created_at, offset_hours=offset).toordinal() < since:
            continue
        code = codes.get(order.customer_id)
        if code is None:
            continue
        counts[code] = counts.get(code, 0) + 1
        bucket = items.setdefault(code, set())
        for line in orders.lines_of(tx, order.id):
            bucket.add(line.item_id)
    names = {
        partner.code: partner.name
        for partner in partners.list_partners(tx, role=PartnerRole.CUSTOMER, limit=MAX_ROWS)
    }
    return sorted(
        [
            CustomerBasket(
                customer=code,
                name=names.get(code, code),
                items=len(bucket),
                orders=counts.get(code, 0),
            )
            for code, bucket in items.items()
        ],
        key=lambda row: (-row.items, row.customer),
    )
