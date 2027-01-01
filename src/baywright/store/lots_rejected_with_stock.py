"""
Rejected lots that still hold stock.

Rejecting a lot stops allocation from taking it, which is what a rejection is for. It does not
take the units off the shelf: they sit in the location, they are counted at every count, and
they appear in no shortage because the allocator cannot see them. That is money the warehouse
is holding with nothing to do with it, and the only way to find it today is to read the lot
list beside the stock list by hand.

Every rejected lot with units on hand is listed, the one holding most first.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.spec.enums import LotStatus
from baywright.store.stock_totals import LotStock as RejectedStock
from baywright.store.stock_totals import by_status


def lots_with_stock(tx: Transaction) -> list[RejectedStock]:
    """Every rejected lot with units on hand, the most units first."""
    return by_status(tx, LotStatus.REJECTED)
