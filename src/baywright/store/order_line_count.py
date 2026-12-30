"""How many lines each order carried, month by month.

An order count says how many documents arrived and not how much picking they were: forty orders of
one line each is forty walks for forty picks, and one order of forty lines is one walk for the same
work. The order lines are on the record, so the average is arithmetic over them.

The month is the month the order was created in, which is when the work arrived. An order with no
lines is still an order and still counted, because somebody had to open it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class OrderLines:
    """One month of orders: how many orders, how many lines, and the average."""

    month: str
    orders: int
    lines: int

    @property
    def average_lines(self) -> int:
        """How many lines one order of that month carried on average, to the nearest line."""
        if self.orders == 0:
            return 0
        whole, remainder = divmod(self.lines, self.orders)
        return whole + 1 if remainder * 2 >= self.orders else whole


def by_month(tx: Transaction) -> list[OrderLines]:
    """Every month with an order in it, oldest month first."""
    rows = tx.query_all(
        "SELECT o.created_at AS created_at, "
        "(SELECT COUNT(*) FROM order_line line WHERE line.order_id = o.id) AS lines "
        "FROM outbound_order o",
    )
    running: dict[str, list[int]] = {}
    for row in rows:
        month = str(row["created_at"])[:7]
        entry = running.setdefault(month, [0, 0])
        entry[0] += 1
        entry[1] += int(row["lines"])
    return [
        OrderLines(month=month, orders=counts[0], lines=counts[1])
        for month, counts in sorted(running.items())
    ]
