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

from baywright.db.connection import Transaction
from baywright.spec.enums import ReceiptStatus
from baywright.store import receiving
from baywright.store.lag import Lag, wait_order
from baywright.store.lag import PostingWait as ReceiptWait


class ReceiptPostLag(Lag[ReceiptWait]):
    """Live receipts ranked by time to post."""


def report(tx: Transaction, *, limit: int | None = None) -> ReceiptPostLag:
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
    rows.sort(key=wait_order)
    return ReceiptPostLag(rows=rows)
