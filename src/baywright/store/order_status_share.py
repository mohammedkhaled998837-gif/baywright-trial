"""
What part of the orders in the book is in each state.

A count of open orders says how much work is waiting; it does not say whether the waiting is
spread over the states or piled in one. A book of a hundred orders of which ninety are still
unallocated is a warehouse that has taken the orders and not started; a book where the ninety
are allocated is one waiting for a picker. The orders carry their state, so the split is
arithmetic over rows already on the record.

Every order counts, whatever its state, because the question is what the book is made of and a
shipped order is part of the answer. The share is of the orders in the book, not of the money,
since an order carries no money until it is billed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import orders

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class StatusShare:
    """One state of the order book: how many orders are in it and what part of the book that is."""

    status: str
    orders: int


def by_status(tx: Transaction) -> list[tuple[StatusShare, int]]:
    """Each state with its part of the order book, the fullest first."""
    running: dict[str, int] = {}
    for order in orders.list_orders(tx, limit=MAX_ROWS):
        status = order.status.value
        running[status] = running.get(status, 0) + 1
    whole = sum(running.values())
    found = [StatusShare(status=status, orders=count) for status, count in running.items()]
    ranked = sorted(found, key=lambda row: (-row.orders, row.status))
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
