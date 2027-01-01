"""
How long a picked order waited before it was packed.

Picking takes stock off a shelf and puts it in staging. Packing closes the boxes and frees
the staging place. Between the two the order is work that is finished enough to look done
and not finished enough to leave, and the staging bay it sits in cannot be used for the next
order.

The wait is read from the audit trail, which records the moment each order changed status,
so it measures the gap the warehouse actually lived rather than the gap between two dates
somebody typed in. An order that was picked and never packed carries no wait and is counted
separately, because a missing pack averaged in as zero would read as a fast pack.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from baywright.db.connection import Transaction
from baywright.store.lag import Lag, minutes_between, order_waits


@dataclass(frozen=True, slots=True)
class PackWait:
    """One order: when it was picked, when it was packed, and how long that took."""

    number: str
    picked_at: datetime
    packed_at: datetime | None

    @property
    def minutes(self) -> int | None:
        """Minutes between the pick and the pack, or nothing when it was never packed."""
        return minutes_between(self.picked_at, self.packed_at)


class PackLag(Lag[PackWait]):
    """Picked orders ranked by time to pack."""


def report(tx: Transaction, *, limit: int | None = None) -> PackLag:
    return PackLag(order_waits(tx, "order.pick", "order.packed", PackWait, limit=limit))
