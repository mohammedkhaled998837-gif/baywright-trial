"""
Stock that goes off soon, and where it is sitting.

An expiry report that only lists what has already expired is a list of losses. The useful
one is read before the date: which lots are close enough to the end of their life that they
should be sold first, moved to a pick face, or written off while there is still somebody to
tell.

The window is counted in days from the day the page is read, and a lot with no expiry is
left out: it has no date to be close to, and mixing it in would bury the pallets that do.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, locations, stock, warehouse
from baywright.store import lots as lot_store

MAX_ROWS: Final[int] = 500
DEFAULT_DAYS: Final[int] = 30


@dataclass(frozen=True, slots=True)
class Expiring:
    """One lot with a date, where it sits and how long it has left."""

    sku: str
    lot_code: str
    place: str
    quantity: Quantity
    expires_on: date
    days_left: int


@dataclass(frozen=True, slots=True)
class ExpiryReport:
    """Every lot expiring inside the window, soonest first."""

    as_of: date
    within_days: int
    rows: list[Expiring]

    @property
    def quantity(self) -> Quantity:
        """How much stock expires inside the window."""
        total = Quantity.zero()
        for row in self.rows:
            total = total + row.quantity
        return total

    @property
    def lots(self) -> int:
        """How many lots expire inside the window."""
        return len(self.rows)


def report(
    tx: Transaction, *, as_of: date, within_days: int = DEFAULT_DAYS, limit: int = MAX_ROWS
) -> ExpiryReport:
    """Read the lots expiring inside the window, soonest first."""
    offset = warehouse.offset_hours(tx)
    skus = items.skus_by_id(tx, limit=limit)
    places = {place.id: place.code for place in locations.list_locations(tx, limit=limit)}
    lots = _lot_codes(tx, limit=limit)
    rows: list[Expiring] = []
    for entry in stock.on_hand(tx, limit=limit):
        if entry.expires_at is None or entry.quantity.milli <= 0:
            continue
        expires_on = day_of(entry.expires_at, offset_hours=offset)
        left = (expires_on - as_of).days
        if left < 0 or left > within_days:
            continue
        rows.append(
            Expiring(
                sku=skus.get(entry.item_id, entry.item_id),
                lot_code=lots.get(entry.lot_id or "", entry.lot_id or ""),
                place=places.get(entry.location_id or "", "unplaced"),
                quantity=entry.quantity,
                expires_on=expires_on,
                days_left=left,
            )
        )
    rows.sort(key=lambda row: (row.expires_on, row.sku))
    return ExpiryReport(as_of=as_of, within_days=within_days, rows=rows)


def _lot_codes(tx: Transaction, *, limit: int) -> dict[str, str]:
    """Every lot's code by identifier, so a row can print the label on the pallet."""
    return {lot.id: lot.code for lot in lot_store.list_lots(tx, limit=limit)}


__all__ = ["DEFAULT_DAYS", "MAX_ROWS", "Expiring", "ExpiryReport", "report"]
