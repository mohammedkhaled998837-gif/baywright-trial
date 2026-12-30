"""How long the stock has sat: every lot on the shelf, dated from the day it arrived.

A warehouse that only counts quantity cannot see the pallet that has not moved in a year. It
occupies a location, it may expire, and the money that bought it is asleep - but nothing on a
stock page says so, because the quantity is exactly the same as the day it arrived.

So this dates every lot that still holds stock, oldest first, with how long it has been there
and when it expires. The age is counted from the arrival the ledger recorded, not from the
receipt's paperwork: what matters is when the goods actually came through the door.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items as item_store
from baywright.store import lots, stock, warehouse

MAX_LOTS: Final[int] = 500

DEFAULT_OLDER_THAN: Final[int] = 90


@dataclass(frozen=True, slots=True)
class AgedLot:
    """One lot still on the shelf, with how long it has been there."""

    lot: str
    item_sku: str
    quantity: Quantity
    arrived_on: date
    days_held: int
    expires_on: date | None

    @property
    def expires_in_days(self) -> int | None:
        """Days of shelf life the lot arrived with, which can be negative once it has expired."""
        if self.expires_on is None:
            return None
        return (self.expires_on - self.arrived_on).days


def report(
    tx: Transaction,
    *,
    as_of: date,
    older_than: int | None = None,
    expiring_within: int | None = None,
) -> list[AgedLot]:
    """Every lot still holding stock, the longest-held first.

    ``expiring_within`` keeps the lots whose shelf life runs out inside that many days, already
    expired ones included: the question behind it is which pallets have to move first, and a lot
    that expired last week is the first of them, not a lot the filter hides.
    """
    quantities: dict[str, int] = {}
    for entry in stock.on_hand(tx, limit=MAX_LOTS):
        if entry.lot_id is None:
            continue
        quantities[entry.lot_id] = quantities.get(entry.lot_id, 0) + entry.quantity.milli
    offset = warehouse.offset_hours(tx)
    found: list[AgedLot] = []
    for lot in lots.list_lots(tx, limit=MAX_LOTS):
        held = quantities.get(lot.id, 0)
        if held <= 0:
            continue
        item = item_store.require(tx, lot.item_id)
        arrived = day_of(lot.received_at, offset_hours=offset)
        days = max(0, (as_of - arrived).days)
        if older_than is not None and days < older_than:
            continue
        expires_on = None if lot.expires_at is None else day_of(lot.expires_at, offset_hours=offset)
        if expiring_within is not None and (
            expires_on is None or (expires_on - as_of).days > expiring_within
        ):
            continue
        found.append(
            AgedLot(
                lot=lot.code,
                item_sku=item.sku,
                quantity=Quantity(held),
                arrived_on=arrived,
                days_held=days,
                expires_on=(
                    None if lot.expires_at is None else day_of(lot.expires_at, offset_hours=offset)
                ),
            )
        )
    return sorted(found, key=lambda entry: (-entry.days_held, entry.lot))
