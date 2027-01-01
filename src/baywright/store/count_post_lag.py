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

from baywright.db.connection import Transaction
from baywright.spec.enums import CountStatus
from baywright.store import counting
from baywright.store.lag import Lag, wait_order
from baywright.store.lag import PostingWait as CountWait


class CountPostLag(Lag[CountWait]):
    """Live counts ranked by time to post."""


def report(tx: Transaction, *, limit: int | None = None) -> CountPostLag:
    """Read the live counts and measure the wait to the posting."""
    rows = [
        CountWait(number=count.number, opened_at=count.created_at, posted_at=count.posted_at)
        for count in counting.list_counts(tx, limit=limit)
        if count.status is not CountStatus.CANCELLED
    ]
    rows.sort(key=wait_order)
    return CountPostLag(rows=rows)
