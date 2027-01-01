"""
How old each lot in the building is, and how long it has left.

A lot is the unit a pallet actually is: one delivery, one expiry date, one label on the
side. The item page adds lots up and hides the pallet that has been there longest; this page
keeps them apart, so a lot received in the spring and a lot received last week read as two
different problems instead of one average.

Age runs from the day the lot was received. A lot with no expiry date carries no days left,
which is itself worth seeing: stock nobody can date is stock nobody can rotate.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from baywright.clock import day_of, expiry_day
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, lots, stock, warehouse
from baywright.store.history import historical


@dataclass(frozen=True, slots=True)
class LotAge:
    """One lot: its item, how old it is, how long it has left and how much of it is here."""

    code: str
    sku: str
    age_days: int
    days_left: int | None
    quantity: Quantity


@dataclass(frozen=True, slots=True)
class AgesByLot:
    """Every lot holding stock, the oldest first."""

    as_of: date
    rows: list[LotAge]

    @property
    def quantity(self) -> Quantity:
        """How much stock sits in lots at all."""
        total = Quantity.zero()
        for row in self.rows:
            total = total + row.quantity
        return total

    @property
    def undated(self) -> int:
        """How many lots have no expiry date."""
        return sum(1 for row in self.rows if row.days_left is None)


@historical
def report(
    tx: Transaction, *, as_of: date, limit: int | None = None, sku: str | None = None
) -> AgesByLot:
    """Read every lot holding stock and date it.

    ``sku`` keeps one item's lots, which is the question a buyer asks before ordering more of
    something the shelf already holds in three vintages.
    """
    offset = warehouse.offset_hours(tx)
    skus = {item.id: item.sku for item in items.list_items(tx)}
    rows: list[LotAge] = []
    for lot in lots.list_lots(tx, limit=limit):
        quantity = sum(entry.quantity.milli for entry in stock.on_hand(tx, lot_id=lot.id))
        if quantity <= 0:
            continue
        expires = lot.expires_at
        arrived = day_of(lot.received_at, offset_hours=offset)
        row_sku = skus.get(lot.item_id, lot.item_id)
        if sku is not None and row_sku != sku:
            continue
        rows.append(
            LotAge(
                code=lot.code,
                sku=row_sku,
                age_days=max((as_of - arrived).days, 0),
                days_left=(
                    None
                    if expires is None
                    else (expiry_day(expires, offset_hours=offset) - as_of).days
                ),
                quantity=Quantity(quantity),
            )
        )
    rows.sort(key=lambda row: (-row.age_days, row.code))
    return AgesByLot(as_of=as_of, rows=rows)
