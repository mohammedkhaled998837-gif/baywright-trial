"""What the warehouse cannot fill: every open order that is short of stock.

An allocation plan answers one order at a time; the question a buyer asks on Monday is
which orders, together, cannot be filled and by how much. This runs the same plan over
every open order and keeps the ones that come up short, with the stock claimed by the
orders planned before them - so the list is what one walk could actually collect, not
each order measured against a shelf that a previous order has already promised.

The plans are computed, never stored: allocation proposes and picking records, so a
report that read a stored figure would be reading something nobody wrote.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import OrderStatus
from baywright.store import allocation, orders, partners


@dataclass(frozen=True, slots=True)
class ShortOrder:
    """One open order that cannot be filled in full, and by how much."""

    number: str
    customer: str
    lines: int
    ordered: Quantity
    allocated: Quantity
    shortage: Quantity


def short_orders(
    tx: Transaction,
    *,
    strategy: allocation.Strategy = allocation.Strategy.FEFO,
    now: datetime | None = None,
    limit: int = 100,
) -> list[ShortOrder]:
    """Every open order that comes up short, the shortest first.

    Orders are planned in the order they were promised, so an order that asked first
    gets the stock first: the shortage a later order sees is the stock that is really
    left for it.
    """
    claimed: dict[tuple[str, str, str | None], int] = {}
    codes = partners.codes_by_id(tx, limit=limit)
    found: list[ShortOrder] = []
    for order in orders.list_orders(tx, status=OrderStatus.OPEN, limit=limit):
        plan = allocation.plan_order(
            tx, order_id=order.id, strategy=strategy, now=now, claimed=claimed
        )
        shortage = plan.shortage
        if shortage.milli <= 0:
            continue
        ordered = Quantity(sum(line.ordered.milli for line in plan.lines))
        allocated = Quantity(sum(line.allocated.milli for line in plan.lines))
        found.append(
            ShortOrder(
                number=order.number,
                customer=codes.get(order.customer_id, order.customer_id),
                lines=len(plan.lines),
                ordered=ordered,
                allocated=allocated,
                shortage=shortage,
            )
        )
    return sorted(found, key=lambda entry: (-entry.shortage.milli, entry.number))
