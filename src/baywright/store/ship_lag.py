"""
How long a packed order waited before it left the building.

A packed order is finished work standing in the shipping bay. The sooner it leaves, the
sooner the bay is free and the sooner the customer stops wondering, so the gap between the
pack and the departure is the last wait in the order's life and the one the customer
actually feels.

The wait is read from the audit trail, which records each status change as it happened, so
it measures the wait the warehouse lived. An order packed and not yet shipped carries no
wait and is counted separately, because a departure that has not happened averaged in as
zero would read as a fast day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from baywright.db.connection import Transaction
from baywright.store.lag import Lag, minutes_between, order_waits


@dataclass(frozen=True, slots=True)
class ShipWait:
    """One order: when it was packed, when it shipped, and how long that took."""

    number: str
    packed_at: datetime
    shipped_at: datetime | None

    @property
    def minutes(self) -> int | None:
        """Minutes between the pack and the departure, or nothing when it has not shipped."""
        return minutes_between(self.packed_at, self.shipped_at)


class ShipLag(Lag[ShipWait]):
    """Packed orders ranked by time to ship."""


def report(tx: Transaction, *, limit: int | None = None) -> ShipLag:
    return ShipLag(order_waits(tx, "order.packed", "order.ship", ShipWait, limit=limit))
