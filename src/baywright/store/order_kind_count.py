"""
How many kinds of item each order asked for, month by month.

An order line count says how much picking an order was; it does not say whether it was one item
in forty cases or forty different items. The second is forty walks, forty label reads and forty
chances to pick the wrong thing. The order lines carry the item, so the count of kinds is
arithmetic over rows already on the record.

The month is the month the order was created in, which is when the work arrived. An order with
one line asks for one kind, and an order with no lines asks for none.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import document_counts, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class OrderKinds:
    """One month of orders: how many orders, how many kinds in all, and the average."""

    month: str
    orders: int
    kinds: int

    @property
    def average_kinds(self) -> int:
        """How many kinds one order of that month asked for on average, to the nearest kind."""
        return document_counts.average(self.kinds, self.orders)


def by_month(tx: Transaction) -> list[OrderKinds]:
    """Every month with an order in it, oldest month first."""
    support.check_page_size(MAX_ROWS)
    rows = tx.query_all(
        "SELECT o.created_at AS created_at, "
        "(SELECT COUNT(DISTINCT line.item_id) FROM order_line line "
        "WHERE line.order_id = o.id) AS kinds "
        "FROM outbound_order o",
    )
    return document_counts.monthly(rows, "kinds", OrderKinds)
