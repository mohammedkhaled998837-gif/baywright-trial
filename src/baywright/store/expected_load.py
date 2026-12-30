"""
Days when more deliveries are expected than the dock can take.

The dock plan works one day at a time: people, space and a forklift are booked against the
deliveries expected that day. Three or more on one day is the point where the receiving
stops being a queue and becomes a backlog, and it is invisible in a list of draft receipts
sorted by number, because each one looks ordinary on its own.

Every day with three or more draft receipts expected on it is listed, the busiest first,
with the suppliers due.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import ReceiptStatus
from baywright.store import partners, receiving, support

MAX_ROWS: Final[int] = 500
BUSY_AT: Final[int] = 3


@dataclass(frozen=True, slots=True)
class LoadedDay:
    """One day with several deliveries due: the date, how many and which suppliers."""

    expected_on: str
    receipts: int
    suppliers: str


def busy_days(tx: Transaction) -> list[LoadedDay]:
    """Every day with three or more deliveries expected, the busiest first."""
    support.check_page_size(MAX_ROWS)
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    per_day: dict[str, list[str]] = defaultdict(list)
    for receipt in receiving.list_receipts(tx, status=ReceiptStatus.DRAFT, limit=MAX_ROWS):
        if receipt.expected_at is None:
            continue
        per_day[receipt.expected_at.date().isoformat()].append(
            codes.get(receipt.supplier_id, receipt.supplier_id)
        )
    found = [
        LoadedDay(
            expected_on=day,
            receipts=len(suppliers),
            suppliers=", ".join(sorted(suppliers)),
        )
        for day, suppliers in per_day.items()
        if len(suppliers) >= BUSY_AT
    ]
    return sorted(found, key=lambda row: (-row.receipts, row.expected_on))
