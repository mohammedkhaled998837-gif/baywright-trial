"""
How long a count waited between being opened and being posted.

Opening a count freezes what the ledger thinks a place holds; posting it writes the
corrections that make the ledger agree with the shelf. In between, the place is counted and
the book is still wrong, so a count left open is a place nobody can trust and a correction
that has been decided but not written.

The wait runs from the moment the count was opened to the moment it posted, in whole
minutes. A count still in draft carries no wait and is counted separately, because work that
has not finished cannot be averaged in as fast.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import CountStatus
from baywright.store import counting

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CountWait:
    """One count: when it was opened, when it posted, and how long that took."""

    number: str
    opened_at: datetime
    posted_at: datetime | None

    @property
    def minutes(self) -> int | None:
        """Minutes between opening the count and posting it, or nothing while it is a draft."""
        if self.posted_at is None:
            return None
        return max(int((self.posted_at - self.opened_at).total_seconds() // 60), 0)


@dataclass(frozen=True, slots=True)
class CountPostLag:
    """Every live count with its wait, the longest wait first."""

    rows: list[CountWait]

    @property
    def waiting(self) -> int:
        """How many counts are still open."""
        return sum(1 for row in self.rows if row.posted_at is None)

    @property
    def longest(self) -> int:
        """The longest wait in minutes, or zero when nothing posted."""
        return max((row.minutes or 0 for row in self.rows), default=0)

    @property
    def average(self) -> int:
        """The average wait over the counts that posted, in whole minutes."""
        done = [row.minutes or 0 for row in self.rows if row.minutes is not None]
        return 0 if not done else sum(done) // len(done)


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> CountPostLag:
    """Read the live counts and measure the wait to the posting."""
    rows = [
        CountWait(number=count.number, opened_at=count.created_at, posted_at=count.posted_at)
        for count in counting.list_counts(tx, limit=limit)
        if count.status is not CountStatus.CANCELLED
    ]
    rows.sort(key=lambda row: (-(row.minutes if row.minutes is not None else 10**9), row.number))
    return CountPostLag(rows=rows)
