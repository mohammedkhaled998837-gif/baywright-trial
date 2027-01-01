"""
One lot in full: what it is, where it came from and what is left.

The lot list answers which lots exist. It does not answer the question a receiver or an
auditor asks about one pallet: which item it holds, who sent it, when it expires, whether it
is on hold and how much of it is still on a shelf. That means reading the lot list, the
supplier list and the stock list side by side.

This page puts them in one place, for one lot, so a recall or a count can start from a
single record.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from baywright.clock import day_of, expiry_day
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, lots, partners, stock, warehouse
from baywright.store.history import historical


@dataclass(frozen=True, slots=True)
class LotDetail:
    """One lot in full: the item it holds, where it came from, its dates and what is left."""

    code: str
    sku: str
    item_name: str
    supplier: str
    received_on: str
    expires_on: str
    age_days: int
    days_left: int | None
    status: str
    hold_reason: str
    quantity: Quantity
    places: int


@historical
def detail(tx: Transaction, *, reference: str, as_of: date) -> LotDetail:
    """The full record of one lot, named by its identifier or by its code."""
    offset = warehouse.offset_hours(tx)
    lot = lots.resolve(tx, reference)
    item = items.require(tx, lot.item_id)
    codes = partners.codes_by_id(tx)
    units = 0
    places: set[str] = set()
    for row in stock.on_hand(tx, lot_id=lot.id):
        units += row.quantity.milli
        if row.location_id is not None and row.quantity.milli > 0:
            places.add(row.location_id)
    received = day_of(lot.received_at, offset_hours=offset)
    expires_on = ""
    days_left: int | None = None
    if lot.expires_at is not None:
        expires = expiry_day(lot.expires_at, offset_hours=offset)
        expires_on = expires.isoformat()
        days_left = (expires - as_of).days
    return LotDetail(
        code=lot.code,
        sku=item.sku,
        item_name=item.name,
        supplier=codes.get(lot.supplier_id, lot.supplier_id) if lot.supplier_id else "",
        received_on=received.isoformat(),
        expires_on=expires_on,
        age_days=max(0, (as_of - received).days),
        days_left=days_left,
        status=lot.status.value,
        hold_reason=lot.hold_reason or "",
        quantity=Quantity(units),
        places=len(places),
    )
