"""
Deliveries that were expected and never arrived.

A draft receipt whose expected date has passed is a delivery somebody planned for and then
forgot to receive: either it came and nobody posted it, or it never came and nobody chased
the supplier. Both are invisible in a list of draft receipts, because a draft is a draft
whether it is due tomorrow or was due last month, and the second one is the only evidence a
supplier is late.

Only draft receipts whose expected date is before today are listed, the oldest first.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.spec.enums import ReceiptStatus
from baywright.store import partners, receiving, support, warehouse

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class OverdueReceipt:
    """One receipt that was due and was never received: its number, supplier and due date."""

    number: str
    supplier: str
    expected_on: str
    days_late: int


def overdue_receipts(
    tx: Transaction,
    *,
    now: datetime | None = None,
) -> list[OverdueReceipt]:
    """Every draft receipt whose expected date has passed, the oldest first."""
    support.check_page_size(MAX_ROWS)
    offset = warehouse.offset_hours(tx)
    today = day_of(now or datetime.now(tz=timezone.utc), offset_hours=offset)
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    found = [
        OverdueReceipt(
            number=receipt.number,
            supplier=codes.get(receipt.supplier_id, receipt.supplier_id),
            expected_on=day_of(receipt.expected_at, offset_hours=offset).isoformat(),
            days_late=(today - day_of(receipt.expected_at, offset_hours=offset)).days,
        )
        for receipt in receiving.list_receipts(tx, status=ReceiptStatus.DRAFT, limit=MAX_ROWS)
        if receipt.expected_at is not None
        and day_of(receipt.expected_at, offset_hours=offset) < today
    ]
    return sorted(found, key=lambda row: (row.expected_on, row.number))
