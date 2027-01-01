"""
How long an order waited between being opened and being picked.

An order that is open is a promise to a customer with nothing behind it yet: the stock is
still on a shelf, the paperwork is still moving, and the clock is running against the date
the customer was given. The wait from opening to the first pick is the part of the order's
life the warehouse controls before anybody touches a pallet.

The moments are read from the audit trail, which records each status change as it happened.
An order that has not been picked carries no wait and is counted separately, because an
unfinished pick averaged in as zero would read as a fast warehouse.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from baywright.db.connection import Transaction
from baywright.store.lag import Lag, minutes_between, order_waits


@dataclass(frozen=True, slots=True)
class PickWait:
    """One order: when it was opened, when it was picked, and how long that took."""

    number: str
    opened_at: datetime
    picked_at: datetime | None

    @property
    def minutes(self) -> int | None:
        """Minutes between the open and the pick, or nothing when it was never picked."""
        return minutes_between(self.opened_at, self.picked_at)


class PickLag(Lag[PickWait]):
    """Opened orders ranked by time to pick."""


def report(tx: Transaction, *, limit: int | None = None) -> PickLag:
    return PickLag(order_waits(tx, "order.open", "order.pick", PickWait, limit=limit))
