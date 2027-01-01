"""
The orders still sitting in draft.

A draft order is a request that has been written down and not placed: the lines are there,
the customer is there, and nothing has been promised to anybody. Left in draft it is a half-
typed order that the next person reads as work in hand, and a customer who thinks an order
exists when none does.

Each draft is listed with how long it has been open and how many lines it carries, the
oldest first, because a draft from last month is not an order anybody still means.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from baywright.db.connection import Transaction
from baywright.spec.enums import OrderStatus
from baywright.store import orders, partners, support, warehouse
from baywright.store.history import historical


@dataclass(frozen=True, slots=True)
class DraftOrder:
    """One draft order: who it is for, how long it has been open and how many lines it has."""

    number: str
    customer: str
    opened_on: date
    days: int
    lines: int


@dataclass(frozen=True, slots=True)
class DraftOrders:
    """Every order still in draft, the oldest first."""

    as_of: date
    rows: list[DraftOrder]

    @property
    def lines(self) -> int:
        """How many lines are waiting on an order nobody placed."""
        return sum(row.lines for row in self.rows)

    @property
    def empty(self) -> int:
        """How many drafts carry no lines at all."""
        return sum(1 for row in self.rows if row.lines == 0)


@historical
def report(tx: Transaction, *, as_of: date, limit: int | None = None) -> DraftOrders:
    """Read the draft orders and measure how long each has been open."""
    support.check_page_size(limit)
    codes = {partner.id: partner.code for partner in partners.list_partners(tx)}
    rows: list[DraftOrder] = []
    for order in orders.list_orders(tx, status=OrderStatus.DRAFT, limit=limit):
        opened = warehouse.calendar_day(tx, order.created_at)
        rows.append(
            DraftOrder(
                number=order.number,
                customer=codes.get(order.customer_id, order.customer_id),
                opened_on=opened,
                days=max((as_of - opened).days, 0),
                lines=len(orders.lines_of(tx, order.id)),
            )
        )
    rows.sort(key=lambda row: (-row.days, row.number))
    return DraftOrders(as_of=as_of, rows=rows)
