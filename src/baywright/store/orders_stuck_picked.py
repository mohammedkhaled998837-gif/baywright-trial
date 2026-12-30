"""
Orders that were picked and never left.

A picked order has stock set aside against it: the units are off the shelf, out of the total,
and promised to a customer. Until it ships, that stock is neither sellable nor gone, and the
order sits in every count of open work without ever being late, because a picked order has no
date it must meet.

Every picked order is listed with the day it was last touched, the one waiting longest first,
because the question a page like this answers is which of them somebody forgot.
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
class StuckOrder:
    """One picked order that never shipped: its number, customer and when it last moved."""

    number: str
    customer: str
    last_moved_on: date
    days_stuck: int


def stuck_orders(tx: Transaction, *, as_of: date) -> list[StuckOrder]:
    """Every picked order that has not shipped, the one waiting longest first."""
    support.check_page_size(MAX_ROWS)
    offset = warehouse.offset_hours(tx)
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    found = []
    for order in orders.list_orders(tx, status=OrderStatus.PICKED, limit=MAX_ROWS):
        moved_on = day_of(order.updated_at, offset_hours=offset)
        found.append(
            StuckOrder(
                number=order.number,
                customer=codes.get(order.customer_id, order.customer_id),
                last_moved_on=moved_on,
                days_stuck=max(0, (as_of - moved_on).days),
            )
        )
    return sorted(found, key=lambda row: (row.last_moved_on, row.number))
