"""
Deliveries expected today.

Today's dock plan is the one page a receiver can act on: which doors are taken, which
suppliers to expect and what has to be clear before they arrive. It is built from the
expected dates on the draft receipts, and it is nowhere in the book as a page, so it gets
built by hand every morning from a list sorted by number.

Every draft receipt expected today is listed with its supplier and what it carries, by
supplier.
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
class TodayReceipt:
    """One delivery due today: its number and the supplier bringing it."""

    number: str
    supplier: str


def due_today(
    tx: Transaction,
    *,
    now: datetime | None = None,
) -> list[TodayReceipt]:
    """Every draft receipt expected today, by supplier then number."""
    support.check_page_size(MAX_ROWS)
    offset = warehouse.offset_hours(tx)
    today = day_of(now or datetime.now(tz=timezone.utc), offset_hours=offset)
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    found = [
        TodayReceipt(
            number=receipt.number,
            supplier=codes.get(receipt.supplier_id, receipt.supplier_id),
        )
        for receipt in receiving.list_receipts(tx, status=ReceiptStatus.DRAFT, limit=MAX_ROWS)
        if receipt.expected_at is not None
        and day_of(receipt.expected_at, offset_hours=offset) == today
    ]
    return sorted(found, key=lambda row: (row.supplier, row.number))
