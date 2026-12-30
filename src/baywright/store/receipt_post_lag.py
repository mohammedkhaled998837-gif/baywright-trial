"""
How long a receipt waited between being opened and being posted.

A receipt is opened when the paperwork arrives and posted when somebody has counted the
pallet and written down what actually came. Until it posts, the stock is in the building and
not in the ledger, so nobody can put it away and nobody can promise it. The wait is the gap
the supplier's delivery spends in limbo, and it is the first number a receiving desk should
be judged on.

The wait is measured from the day the receipt was written to the moment it posted, in whole
minutes. A draft that never posted carries no wait and is counted separately, because an
unfinished receipt averaged in as zero would hide the pallets nobody has touched.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import ReceiptStatus
from baywright.store import receiving

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ReceiptWait:
    """One receipt: when it was written, when it posted, and how long that took."""

    number: str
    opened_at: datetime
    posted_at: datetime | None

    @property
    def minutes(self) -> int | None:
        """Minutes between writing the receipt and posting it, or nothing while it is a draft."""
        if self.posted_at is None:
            return None
        return max(int((self.posted_at - self.opened_at).total_seconds() // 60), 0)


@dataclass(frozen=True, slots=True)
class ReceiptPostLag:
    """Every live receipt with its wait, the longest wait first."""

    rows: list[ReceiptWait]

    @property
    def waiting(self) -> int:
        """How many receipts are still drafts."""
        return sum(1 for row in self.rows if row.posted_at is None)

    @property
    def longest(self) -> int:
        """The longest wait in minutes, or zero when nothing posted."""
        return max((row.minutes or 0 for row in self.rows), default=0)

    @property
    def average(self) -> int:
        """The average wait over the receipts that posted, in whole minutes."""
        done = [row.minutes or 0 for row in self.rows if row.minutes is not None]
        return 0 if not done else sum(done) // len(done)


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> ReceiptPostLag:
    """Read the live receipts and measure the wait to the posting."""
    rows = [
        ReceiptWait(
            number=receipt.number,
            opened_at=receipt.created_at,
            posted_at=receipt.posted_at,
        )
        for receipt in receiving.list_receipts(tx, limit=limit)
        if receipt.status is not ReceiptStatus.CANCELLED
    ]
    rows.sort(key=lambda row: (-(row.minutes if row.minutes is not None else 10**9), row.number))
    return ReceiptPostLag(rows=rows)
