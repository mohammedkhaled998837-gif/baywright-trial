"""
The open orders that cannot be picked in full, and by how much.

One order checked by hand is a question; every open order checked together is a morning's
work: which customers are about to be told their order is short, and which line is the
reason. That answer is only useful before the picking starts, so it is read from the open
orders rather than the shipped ones.

An order with no lines is not short, it is unfinished, and it is left out: an order nobody
has filled in yet would otherwise top a list of shortages with nothing behind it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import order_pickable, orders, partners

MAX_ROWS: Final[int] = 500
OPEN_STATUSES: Final[tuple[str, ...]] = ("draft", "open", "picked")


@dataclass(frozen=True, slots=True)
class ShortOrder:
    """One open order that cannot be picked in full: how many lines and how much is missing."""

    number: str
    customer: str
    status: str
    lines: int
    short_lines: int
    short: Quantity


@dataclass(frozen=True, slots=True)
class ShortReport:
    """Every open order with a shortage, the worst first."""

    checked: int
    shorts: list[ShortOrder]

    @property
    def short_lines(self) -> int:
        """How many lines across the orders cannot be picked."""
        return sum(order.short_lines for order in self.shorts)

    @property
    def short(self) -> Quantity:
        """How much stock in total is missing."""
        total = Quantity.zero()
        for order in self.shorts:
            total = total + order.short
        return total


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> ShortReport:
    """Check every open order with lines against the stock on pick faces."""
    codes = {partner.id: partner.code for partner in partners.list_partners(tx, limit=limit)}
    checked = 0
    found: list[ShortOrder] = []
    for order in orders.list_orders(tx, limit=limit):
        if order.status.value not in OPEN_STATUSES:
            continue
        checked_lines = order_pickable.check(tx, number=order.number)
        if not checked_lines.lines:
            continue
        checked += 1
        if checked_lines.ready:
            continue
        missing = Quantity.zero()
        for line in checked_lines.lines:
            missing = missing + line.short
        found.append(
            ShortOrder(
                number=order.number,
                customer=codes.get(order.customer_id, order.customer_id),
                status=order.status.value,
                lines=len(checked_lines.lines),
                short_lines=checked_lines.short,
                short=missing,
            )
        )
    found.sort(key=lambda order: (-order.short.milli, order.number))
    return ShortReport(checked=checked, shorts=found)
