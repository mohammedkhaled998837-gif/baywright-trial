"""
Open orders nobody gave a date.

An order with no requested date is work with no deadline: it never appears on a plan, it never
counts as late, and it is picked whenever somebody gets to it. It is not the same as an order
that is late, because nothing was ever promised, and it is not the same as a draft, because a
draft is not yet work.

Only orders that are still open are listed. A shipped order without a date is history, and a
cancelled one is not work at all.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.spec.enums import OrderStatus
from baywright.store import orders, partners, support, warehouse

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class UndatedOrder:
    """One open order with no date: its number, its customer and when it was opened."""

    number: str
    customer: str
    opened_on: date
    days_open: int


def orders_without_a_date(tx: Transaction, *, as_of: date) -> list[UndatedOrder]:
    """Every open order with no requested date, the oldest first."""
    support.check_page_size(MAX_ROWS)
    offset = warehouse.offset_hours(tx)
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    found = []
    for order in orders.list_orders(tx, status=OrderStatus.OPEN, limit=MAX_ROWS):
        if order.requested_at is not None:
            continue
        opened_on = day_of(order.created_at, offset_hours=offset)
        found.append(
            UndatedOrder(
                number=order.number,
                customer=codes.get(order.customer_id, order.customer_id),
                opened_on=opened_on,
                days_open=max(0, (as_of - opened_on).days),
            )
        )
    return sorted(found, key=lambda row: (row.opened_on, row.number))
