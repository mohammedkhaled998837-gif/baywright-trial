"""
Lots on hold that still hold stock.

A hold is the softer of the two stops: the lot stays available to nothing while somebody
decides whether the units are good. Unlike a rejection, a hold is meant to end, and the
stock behind it is usually still sellable, which is exactly why it is worth a list: a hold
nobody lifted is stock the warehouse paid for and cannot sell, and it does not appear in a
shortage because the ledger still counts it.

Every held lot with units on hand is listed, the one holding most first.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.spec.enums import LotStatus
from baywright.store.stock_totals import LotStock as HeldStock
from baywright.store.stock_totals import by_status


def lots_with_stock(tx: Transaction) -> list[HeldStock]:
    """Every held lot with units on hand, the most units first."""
    return by_status(tx, LotStatus.HOLD)
