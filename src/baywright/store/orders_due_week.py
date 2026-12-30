"""
Open orders due in the next seven days.

The week ahead is the only horizon a warehouse can still do something about: stock can be
moved, a supplier can be called, a customer can be told. An order due inside it that nobody
has allocated is a promise already running out, and it is invisible in a list of open orders
sorted by number.

Every open order whose requested date falls between today and a week from today is listed
with how many days are left, the soonest first.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.spec.enums import OrderStatus
from baywright.store import orders, partners, support, warehouse

MAX_ROWS: Final[int] = 500
HORIZON_DAYS: Final[int] = 7


@dataclass(frozen=True, slots=True)
class DueOrder:
    """One order due this week: its number, customer, due date and the days left."""

    number: str
    customer: str
    due_on: str
    days_left: int


def orders_due(
    tx: Transaction,
    *,
    now: datetime | None = None,
) -> list[DueOrder]:
    """Every open order due within the next week, the soonest first."""
    support.check_page_size(MAX_ROWS)
    offset = warehouse.offset_hours(tx)
    today = day_of(now or datetime.now(tz=timezone.utc), offset_hours=offset)
    horizon = today + timedelta(days=HORIZON_DAYS)
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    found = []
    for order in orders.list_orders(tx, status=OrderStatus.OPEN, limit=MAX_ROWS):
        if order.requested_at is None:
            continue
        due = day_of(order.requested_at, offset_hours=offset)
        if today <= due <= horizon:
            found.append(
                DueOrder(
                    number=order.number,
                    customer=codes.get(order.customer_id, order.customer_id),
                    due_on=due.isoformat(),
                    days_left=(due - today).days,
                )
            )
    return sorted(found, key=lambda row: (row.due_on, row.number))
