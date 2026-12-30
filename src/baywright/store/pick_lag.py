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
from typing import Final

from baywright.clock import from_text
from baywright.db.connection import Transaction
from baywright.store import support

MAX_ROWS: Final[int] = 500

_STAMPS: Final[str] = (
    "SELECT o.number AS number,"
    " (SELECT MIN(a.occurred_at) FROM audit_log a"
    "  WHERE a.entity_id = o.id AND a.action = 'order.open') AS opened_at,"
    " (SELECT MIN(a.occurred_at) FROM audit_log a"
    "  WHERE a.entity_id = o.id AND a.action = 'order.pick') AS picked_at"
    " FROM outbound_order o ORDER BY o.number LIMIT ?"
)


@dataclass(frozen=True, slots=True)
class PickWait:
    """One order: when it was opened, when it was picked, and how long that took."""

    number: str
    opened_at: datetime
    picked_at: datetime | None

    @property
    def minutes(self) -> int | None:
        """Minutes between the open and the pick, or nothing when it was never picked."""
        if self.picked_at is None:
            return None
        return max(int((self.picked_at - self.opened_at).total_seconds() // 60), 0)


@dataclass(frozen=True, slots=True)
class PickLag:
    """Every opened order with its wait, the longest wait first."""

    rows: list[PickWait]

    @property
    def waiting(self) -> int:
        """How many open orders have not been picked."""
        return sum(1 for row in self.rows if row.picked_at is None)

    @property
    def longest(self) -> int:
        """The longest wait in minutes, or zero when nothing was picked."""
        return max((row.minutes or 0 for row in self.rows), default=0)

    @property
    def average(self) -> int:
        """The average wait over the orders that were picked, in whole minutes."""
        done = [row.minutes or 0 for row in self.rows if row.minutes is not None]
        return 0 if not done else sum(done) // len(done)


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> PickLag:
    """Read the opened orders and measure the wait to the pick."""
    support.check_page_size(limit)
    rows: list[PickWait] = []
    for row in tx.query_all(_STAMPS, (limit,)):
        if row["opened_at"] is None:
            continue
        picked = row["picked_at"]
        rows.append(
            PickWait(
                number=str(row["number"]),
                opened_at=from_text(row["opened_at"]),
                picked_at=None if picked is None else from_text(picked),
            )
        )
    rows.sort(key=lambda row: (-(row.minutes if row.minutes is not None else 10**9), row.number))
    return PickLag(rows=rows)
