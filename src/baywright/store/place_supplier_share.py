"""
Whose stock is standing in each place.

Putaway rules usually say what may go where by kind and by item. They rarely say whose
pallet it is, and that is what decides whether a place can be emptied: a shelf holding one
supplier's lots can be cleared in one walk, a shelf holding four suppliers' lots is four
conversations before anything moves.

The share is counted in lots per place, the largest supplier first, so a mixed shelf reads
as mixed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import locations, lots, partners, stock

MAX_ROWS: Final[int] = 500
NOWHERE: Final[str] = "no place recorded"


@dataclass(frozen=True, slots=True)
class PlaceSupplier:
    """One place: the supplier with the most lots there and what part of the place that is."""

    place: str
    supplier: str
    lots: int
    total: int
    share: int


@dataclass(frozen=True, slots=True)
class PlaceSupplierMix:
    """Every place holding stock, the most mixed first."""

    rows: list[PlaceSupplier]

    @property
    def mixed(self) -> int:
        """How many places hold stock from more than one supplier."""
        return sum(1 for row in self.rows if row.total > row.lots)


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> PlaceSupplierMix:
    """Add the stock in each place up by the supplier that sent it."""
    codes = {place.id: place.code for place in locations.list_locations(tx, limit=limit)}
    suppliers = {partner.id: partner.code for partner in partners.list_partners(tx, limit=limit)}
    by_lot = {lot.id: lot for lot in lots.list_lots(tx, limit=limit)}
    counted: dict[str, dict[str, int]] = {}
    for entry in stock.on_hand(tx, limit=limit):
        if entry.quantity.milli <= 0 or entry.lot_id is None:
            continue
        lot = by_lot.get(entry.lot_id)
        if lot is None or lot.supplier_id is None:
            continue
        place = codes.get(entry.location_id or "", NOWHERE)
        supplier = suppliers.get(lot.supplier_id, lot.supplier_id)
        bucket = counted.setdefault(place, {})
        bucket[supplier] = bucket.get(supplier, 0) + 1
    rows = []
    for place, bucket in counted.items():
        total = sum(bucket.values())
        supplier, count = max(bucket.items(), key=lambda pair: (pair[1], pair[0]))
        rows.append(
            PlaceSupplier(
                place=place,
                supplier=supplier,
                lots=count,
                total=total,
                share=(count * 100) // total,
            )
        )
    rows.sort(key=lambda row: (-row.total, row.place))
    return PlaceSupplierMix(rows=rows)
