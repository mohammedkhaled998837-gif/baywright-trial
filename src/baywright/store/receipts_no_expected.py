"""
Draft receipts nobody expects on a day.

An expected date is what puts a delivery on the dock plan: it decides which hours are busy,
which people are called in, and whether a supplier is late. A draft receipt with no date is a
delivery that will arrive anyway, unannounced, and be received in whatever gap it finds. It is
also the reason a supplier cannot be judged on lateness, because nothing says when they were
due.

Only draft receipts are listed. A posted receipt has arrived, so its expected date no longer
plans anything.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import ReceiptStatus
from baywright.store import partners, receiving, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class UndatedReceipt:
    """One draft receipt with no expected date: its number, supplier and when it was written."""

    number: str
    supplier: str
    created_at: str


def receipts_without_a_date(tx: Transaction) -> list[UndatedReceipt]:
    """Every draft receipt with no expected date, the oldest first."""
    support.check_page_size(MAX_ROWS)
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    found = [
        UndatedReceipt(
            number=receipt.number,
            supplier=codes.get(receipt.supplier_id, receipt.supplier_id),
            created_at=receipt.created_at.isoformat(),
        )
        for receipt in receiving.list_receipts(tx, status=ReceiptStatus.DRAFT, limit=MAX_ROWS)
        if receipt.expected_at is None
    ]
    return sorted(found, key=lambda row: (row.created_at, row.number))
