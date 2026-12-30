"""Stock that came through the door and has not been put away.

Receiving posts stock to the dock - the staging area, or nowhere at all. Until somebody walks
it to a shelf, that stock is counted, available to allocate, and impossible to pick: the
picker is sent to an aisle and the goods are still by the door. Every warehouse has this
pile, and the only page that shows it is a stock report read line by line by somebody who
knows what an empty location code means.

So this names the pile: what is on the dock, how long it has been there, and what it is worth
to the orders already waiting for it. The age is the useful part - a pallet that landed this
morning is a task, one that has been there a week is a problem.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import LocationKind
from baywright.store import items as item_store
from baywright.store import locations, lots, stock, warehouse

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class UnplacedStock:
    """One item and lot still sitting on the dock."""

    sku: str
    name: str
    lot: str
    quantity: Quantity
    arrived_on: date | None
    days_waiting: int | None


def report(tx: Transaction, *, as_of: date) -> list[UnplacedStock]:
    """Everything on the dock, the longest wait first."""
    offset = warehouse.offset_hours(tx)
    arrivals: dict[str, date] = {}
    for known in lots.list_lots(tx, limit=MAX_ROWS):
        arrivals[known.id] = day_of(known.received_at, offset_hours=offset)
    found: list[UnplacedStock] = []
    for entry in stock.on_hand(tx, limit=MAX_ROWS):
        if entry.location_id is not None:
            place = locations.get(tx, entry.location_id)
            if place is None or place.kind is not LocationKind.STAGING:
                continue
        item = item_store.require(tx, entry.item_id)
        lot_code = ""
        arrived = None
        if entry.lot_id is not None:
            lot = lots.get(tx, entry.lot_id)
            if lot is not None:
                lot_code = lot.code
                arrived = arrivals.get(lot.id)
        found.append(
            UnplacedStock(
                sku=item.sku,
                name=item.name,
                lot=lot_code,
                quantity=entry.quantity,
                arrived_on=arrived,
                days_waiting=None if arrived is None else max(0, (as_of - arrived).days),
            )
        )
    return sorted(
        found,
        key=lambda row: (-(row.days_waiting or 0), row.sku, row.lot),
    )
