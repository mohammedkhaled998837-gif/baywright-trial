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
from typing import Final

from baywright.clock import from_text
from baywright.db.connection import Transaction
from baywright.store import support

MAX_ROWS: Final[int] = 500

_STAMPS: Final[str] = (
    "SELECT o.number AS number,"
    " (SELECT MIN(a.occurred_at) FROM audit_log a"
    "  WHERE a.entity_id = o.id AND a.action = 'order.packed') AS packed_at,"
    " (SELECT MIN(a.occurred_at) FROM audit_log a"
    "  WHERE a.entity_id = o.id AND a.action = 'order.ship') AS shipped_at"
    " FROM outbound_order o ORDER BY o.number LIMIT ?"
)


@dataclass(frozen=True, slots=True)
class ShipWait:
    """One order: when it was packed, when it shipped, and how long that took."""

    number: str
    packed_at: datetime
    shipped_at: datetime | None

    @property
    def minutes(self) -> int | None:
        """Minutes between the pack and the departure, or nothing when it has not shipped."""
        if self.shipped_at is None:
            return None
        return max(int((self.shipped_at - self.packed_at).total_seconds() // 60), 0)


@dataclass(frozen=True, slots=True)
class ShipLag:
    """Every packed order with its wait, the longest wait first."""

    rows: list[ShipWait]

    @property
    def waiting(self) -> int:
        """How many packed orders have not shipped."""
        return sum(1 for row in self.rows if row.shipped_at is None)

    @property
    def longest(self) -> int:
        """The longest wait in minutes, or zero when nothing shipped."""
        return max((row.minutes or 0 for row in self.rows), default=0)

    @property
    def average(self) -> int:
        """The average wait over the orders that shipped, in whole minutes."""
        done = [row.minutes or 0 for row in self.rows if row.minutes is not None]
        return 0 if not done else sum(done) // len(done)


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> ShipLag:
    """Read the packed orders and measure the wait to the departure."""
    support.check_page_size(limit)
    rows: list[ShipWait] = []
    for row in tx.query_all(_STAMPS, (limit,)):
        if row["packed_at"] is None:
            continue
        shipped = row["shipped_at"]
        rows.append(
            ShipWait(
                number=str(row["number"]),
                packed_at=from_text(row["packed_at"]),
                shipped_at=None if shipped is None else from_text(shipped),
            )
        )
    rows.sort(key=lambda row: (-(row.minutes if row.minutes is not None else 10**9), row.number))
    return ShipLag(rows=rows)
