"""
Which items are the ones about to go off.

The supplier page is a conversation and the place page is a walk; this one is the buying
decision: which item to stop ordering for a while, and which to push out of the door first.
It reads the same window and the same rows as the other two, so the three pages always add
up to the same stock.

An item with expiring stock in two places is one row here, with the number of lots and the
soonest date, which is the shape a buyer reads.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import expiry_soon
from baywright.store.history import historical


@dataclass(frozen=True, slots=True)
class ItemExpiry:
    """One item: how many lots expire in the window, how much stock and the soonest date."""

    sku: str
    lots: int
    quantity: Quantity
    soonest: date


@dataclass(frozen=True, slots=True)
class ExpiryByItem:
    """Every item with stock expiring in the window, the soonest date first."""

    as_of: date
    within_days: int
    items: list[ItemExpiry]

    @property
    def quantity(self) -> Quantity:
        """How much stock expires inside the window."""
        total = Quantity.zero()
        for item in self.items:
            total = total + item.quantity
        return total


@historical
def report(
    tx: Transaction,
    *,
    as_of: date,
    within_days: int = expiry_soon.DEFAULT_DAYS,
    limit: int | None = None,
) -> ExpiryByItem:
    """Read the expiring stock and add it up per item."""
    found = expiry_soon.report(tx, as_of=as_of, within_days=within_days, limit=limit)
    counted: dict[str, tuple[int, int, date]] = {}
    for row in found.rows:
        count, total, soonest = counted.get(row.sku, (0, 0, row.expires_on))
        counted[row.sku] = (count + 1, total + row.quantity.milli, min(soonest, row.expires_on))
    rows = [
        ItemExpiry(sku=sku, lots=count, quantity=Quantity(total), soonest=soonest)
        for sku, (count, total, soonest) in counted.items()
    ]
    rows.sort(key=lambda row: (row.soonest, row.sku))
    return ExpiryByItem(as_of=as_of, within_days=within_days, items=rows)
