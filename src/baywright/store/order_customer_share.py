"""What part of the order book each customer is.

An order page says what is waiting and for whom; it does not say that half the book belongs to one
customer whose orders arrive in a single morning. The orders carry the customer, so the share is a
count over rows already on the record, and it is the number that decides how much of a week can be
planned around one account.

The share is of the orders, not of the units: an order is a document somebody has to pick and pack
whatever is on it. Every order counts, because the question is what the book is made of.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import orders, partners

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class CustomerOrders:
    """One customer: how many orders are in the book for them."""

    customer: str
    orders: int


def by_customer(tx: Transaction) -> list[tuple[CustomerOrders, int]]:
    """Each customer with an order, the one with most orders first, with its part of the book."""
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    running: dict[str, int] = {}
    for order in orders.list_orders(tx, limit=MAX_ROWS):
        code = codes.get(order.customer_id, order.customer_id)
        running[code] = running.get(code, 0) + 1
    whole = sum(running.values())
    found = [CustomerOrders(customer=code, orders=count) for code, count in running.items()]
    ranked = sorted(found, key=lambda row: (-row.orders, row.customer))
    return [(row, _share_of(row.orders, whole)) for row in ranked]


def _share_of(part: int, whole: int) -> int:
    """A count's part of a whole in basis points, rounded the way money is rounded here."""
    if whole == 0:
        return 0
    return (
        Money(part)
        .scaled(numerator=BASIS_POINTS, denominator=whole, rounding=Rounding.HALF_UP)
        .cents
    )
