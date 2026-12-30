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
from typing import Final

from baywright.clock import from_text
from baywright.db.connection import Transaction
from baywright.store import support

MAX_ROWS: Final[int] = 500

_STAMPS: Final[str] = (
    "SELECT o.number AS number, o.status AS status,"
    " (SELECT MIN(a.occurred_at) FROM audit_log a"
    "  WHERE a.entity_id = o.id AND a.action = 'order.pick') AS picked_at,"
    " (SELECT MIN(a.occurred_at) FROM audit_log a"
    "  WHERE a.entity_id = o.id AND a.action = 'order.packed') AS packed_at"
    " FROM outbound_order o ORDER BY o.number LIMIT ?"
)


@dataclass(frozen=True, slots=True)
class PackWait:
    """One order: when it was picked, when it was packed, and how long that took."""

    number: str
    picked_at: datetime
    packed_at: datetime | None

    @property
    def minutes(self) -> int | None:
        """Minutes between the pick and the pack, or nothing when it was never packed."""
        if self.packed_at is None:
            return None
        return max(int((self.packed_at - self.picked_at).total_seconds() // 60), 0)


@dataclass(frozen=True, slots=True)
class PackLag:
    """Every picked order with its wait, the longest wait first."""

    rows: list[PackWait]

    @property
    def waiting(self) -> int:
        """How many picked orders have not been packed."""
        return sum(1 for row in self.rows if row.packed_at is None)

    @property
    def longest(self) -> int:
        """The longest wait in minutes, or zero when nothing was packed."""
        return max((row.minutes or 0 for row in self.rows), default=0)

    @property
    def average(self) -> int:
        """The average wait over the orders that were packed, in whole minutes."""
        done = [row.minutes or 0 for row in self.rows if row.minutes is not None]
        return 0 if not done else sum(done) // len(done)


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> PackLag:
    """Read the picked orders and measure the wait to the pack."""
    support.check_page_size(limit)
    rows: list[PackWait] = []
    for row in tx.query_all(_STAMPS, (limit,)):
        if row["picked_at"] is None:
            continue
        packed = row["packed_at"]
        rows.append(
            PackWait(
                number=str(row["number"]),
                picked_at=from_text(row["picked_at"]),
                packed_at=None if packed is None else from_text(packed),
            )
        )
    rows.sort(key=lambda row: (-(row.minutes if row.minutes is not None else 10**9), row.number))
    return PackLag(rows=rows)
