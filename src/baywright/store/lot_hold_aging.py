"""
Lots on hold, and how long they have been sitting there.

A hold stops a pallet from being sold, and nothing else. It does not expire, it does not
remind anybody, and the reason written on it is only read when somebody goes looking. A lot
held for an afternoon is a quarantine; a lot held since March is stock the warehouse has
quietly stopped counting.

The age is counted from the day the hold was recorded, and a held lot with no hold day -
held before the day was recorded - is listed with no age rather than a made-up one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import LotStatus
from baywright.store import items, lots, stock, warehouse

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class HeldLot:
    """One held lot: what it is, how much of it there is and how long it has been held."""

    sku: str
    lot_code: str
    quantity: Quantity
    held_on: date | None
    days_held: int | None
    reason: str


@dataclass(frozen=True, slots=True)
class HoldReport:
    """Every held lot holding stock, the oldest hold first."""

    as_of: date
    lots: list[HeldLot]

    @property
    def quantity(self) -> Quantity:
        """How much stock is standing under a hold."""
        total = Quantity.zero()
        for lot in self.lots:
            total = total + lot.quantity
        return total


def report(tx: Transaction, *, as_of: date, limit: int = MAX_ROWS) -> HoldReport:
    """Read the held lots that still hold stock, the oldest hold first."""
    offset = warehouse.offset_hours(tx)
    skus = items.skus_by_id(tx, limit=limit)
    held = [lot for lot in lots.list_lots(tx, limit=limit) if lot.status is LotStatus.HOLD]
    rows: list[HeldLot] = []
    for lot in held:
        on_hand = stock.on_hand(tx, lot_id=lot.id, limit=limit)
        quantity = sum(entry.quantity.milli for entry in on_hand)
        if quantity <= 0:
            continue
        rows.append(
            HeldLot(
                sku=skus.get(lot.item_id, lot.item_id),
                lot_code=lot.code,
                quantity=Quantity(quantity),
                held_on=None if lot.hold_at is None else day_of(lot.hold_at, offset_hours=offset),
                days_held=None
                if lot.hold_at is None
                else (as_of - day_of(lot.hold_at, offset_hours=offset)).days,
                reason=lot.hold_reason or "",
            )
        )
    rows.sort(key=lambda row: (row.held_on or date.min, row.lot_code))
    return HoldReport(as_of=as_of, lots=rows)
