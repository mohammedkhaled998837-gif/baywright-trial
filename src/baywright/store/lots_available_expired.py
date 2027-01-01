"""
Lots that are past their date and still available.

An expired lot that is still available is stock the allocator will happily take: the plan
skips a lot on hold and a lot rejected, and it has nothing to say about a date, so the units
go on a pick and reach a customer already out of date. Nobody chose that; it is what happens
when the expiry date passes and nothing changes the lot's status.

Every available lot whose expiry date has passed is listed, the oldest first, with the units
still on it.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from baywright.clock import SystemClock, day_of, expiry_day
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import LotStatus
from baywright.store import items, lots, stock, warehouse


@dataclass(frozen=True, slots=True)
class ExpiredLot:
    """One available lot past its date: its code, the item, the date and the units left."""

    code: str
    sku: str
    expired_on: str
    quantity: Quantity


def expired_available(
    tx: Transaction,
    *,
    now: datetime | None = None,
) -> list[ExpiredLot]:
    """Every available lot already past its date, the oldest first."""
    offset = warehouse.offset_hours(tx)
    today = day_of(now or SystemClock().now(), offset_hours=offset)
    available = {
        lot.id: lot
        for lot in lots.list_lots(tx, status=LotStatus.AVAILABLE)
        if lot.expires_at is not None and expiry_day(lot.expires_at, offset_hours=offset) < today
    }
    if not available:
        return []
    skus = items.skus_by_id(tx)
    units: dict[str, int] = defaultdict(int)
    for row in stock.on_hand(tx):
        if row.lot_id is not None and row.lot_id in available:
            units[row.lot_id] += row.quantity.milli
    found = [
        ExpiredLot(
            code=lot.code,
            sku=skus.get(lot.item_id, lot.item_id),
            expired_on=""
            if lot.expires_at is None
            else expiry_day(lot.expires_at, offset_hours=offset).isoformat(),
            quantity=Quantity(units[lot_id]),
        )
        for lot_id, lot in available.items()
    ]
    return sorted(found, key=lambda row: (row.expired_on, row.code))
