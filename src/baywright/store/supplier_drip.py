"""
Suppliers delivering in dribs.

Three deliveries from one supplier in a week is a receiving cost that nobody ordered: each
one needs a door, a signature, a putaway and an invoice to match, and the stock arrives in
pieces too small to fill the shelf it was meant for. It happens when the supplier ships what
they have rather than what was ordered, which is worth knowing before the next order goes
out.

Every supplier with three or more receipts posted in the last week is listed, the busiest
first.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import partners, receiving, support

MAX_ROWS: Final[int] = 500
WINDOW_DAYS: Final[int] = 7
DRIP_AT: Final[int] = 3


@dataclass(frozen=True, slots=True)
class DripSupplier:
    """One supplier delivering in pieces: its code, name and how many deliveries in the window."""

    code: str
    name: str
    deliveries: int


def dripping_suppliers(
    tx: Transaction,
    *,
    now: datetime | None = None,
) -> list[DripSupplier]:
    """Every supplier with three or more deliveries in the last week, the busiest first."""
    support.check_page_size(MAX_ROWS)
    moment = now or datetime.now(tz=timezone.utc)
    since = moment - timedelta(days=WINDOW_DAYS)
    per_supplier: dict[str, int] = defaultdict(int)
    for receipt in receiving.list_receipts(tx, limit=MAX_ROWS):
        if receipt.posted_at is None or receipt.posted_at < since:
            continue
        per_supplier[receipt.supplier_id] += 1
    if not per_supplier:
        return []
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    found = [
        DripSupplier(
            code=codes.get(supplier_id, supplier_id),
            name=supplier_id,
            deliveries=count,
        )
        for supplier_id, count in per_supplier.items()
        if count >= DRIP_AT
    ]
    return sorted(found, key=lambda row: (-row.deliveries, row.code))
