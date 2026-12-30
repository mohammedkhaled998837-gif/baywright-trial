"""
Receipts that were booked in with nothing on them.

A receipt with no lines is a truck somebody opened and closed: the stock either never arrived,
arrived under another receipt, or is on the floor with nothing recording it. It is invisible
in a count of receipts, because it looks like every other one, and obvious in a list of the
receipts that carry nothing.

Only receipts that were posted are listed. A draft receipt with no lines is a receipt still
being written, and it is not a problem until somebody closes it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import partners, receiving, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class EmptyReceipt:
    """One posted receipt with nothing on it: who sent it and when it was posted."""

    number: str
    supplier: str
    posted_at: str


def receipts(tx: Transaction) -> list[EmptyReceipt]:
    """Every posted receipt with no lines, the newest first."""
    support.check_page_size(MAX_ROWS)
    empty = {
        str(row["receipt_id"])
        for row in tx.query_all(
            "SELECT r.id AS receipt_id FROM receipt r "
            "LEFT JOIN receipt_line line ON line.receipt_id = r.id "
            "WHERE line.id IS NULL GROUP BY r.id",
        )
    }
    if not empty:
        return []
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    found = [
        EmptyReceipt(
            number=receipt.number,
            supplier=codes.get(receipt.supplier_id, receipt.supplier_id),
            posted_at=receipt.posted_at.isoformat() if receipt.posted_at else "",
        )
        for receipt in receiving.list_receipts(tx, limit=MAX_ROWS)
        if receipt.id in empty and receipt.posted_at is not None
    ]
    return sorted(found, key=lambda row: (row.posted_at, row.number), reverse=True)
