"""Items nobody has bought: stock that has never left, or left so long ago nobody remembers.

A catalogue grows by addition. Somebody lists an item for one customer, the customer stops
buying it, and the item stays - in the price list, on the shelf, in every stock count. The
cost is not the stock itself but the attention: every report that lists items lists these too.

So this dates the last shipment of each item that is still active. An item with stock and no
shipment in the window is the one to ask about; an item with no stock and no shipment is a
catalogue entry that could go. Both are stated as facts, with the quantity and the last day,
rather than as a recommendation - whether to clear a line is somebody's decision about a
customer, not a page's.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import from_text
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import MoveKind, RecordStatus
from baywright.store import items as item_store
from baywright.store import stock, warehouse
from baywright.store.history import historical

DEFAULT_WINDOW_DAYS: Final[int] = 180


@dataclass(frozen=True, slots=True)
class SlowItem:
    """One active item and the last day anything of it shipped."""

    sku: str
    name: str
    on_hand: Quantity
    last_shipped: date | None
    days_quiet: int | None


def _last_shipped(tx: Transaction) -> dict[str, date]:
    """The last shipment day per item id, read once for the whole page."""
    rows = tx.query_all(
        "SELECT item_id, MAX(occurred_at) AS last_at FROM stock_move "
        "WHERE kind = ? GROUP BY item_id",
        (MoveKind.SHIPMENT.value,),
    )
    return {
        str(row["item_id"]): warehouse.calendar_day(tx, from_text(str(row["last_at"])))
        for row in rows
        if row["last_at"] is not None
    }


@historical
def report(
    tx: Transaction, *, as_of: date, window_days: int = DEFAULT_WINDOW_DAYS
) -> list[SlowItem]:
    """Every active item that has not shipped inside the window, the quietest first."""
    shipped = _last_shipped(tx)
    held: dict[str, int] = {}
    for entry in stock.on_hand(tx):
        held[entry.item_id] = held.get(entry.item_id, 0) + entry.quantity.milli
    found: list[SlowItem] = []
    for item in item_store.list_items(tx):
        if item.status is not RecordStatus.ACTIVE:
            continue
        last = shipped.get(item.id)
        quiet = None if last is None else max(0, (as_of - last).days)
        if quiet is not None and quiet < window_days:
            continue
        found.append(
            SlowItem(
                sku=item.sku,
                name=item.name,
                on_hand=Quantity(held.get(item.id, 0)),
                last_shipped=last,
                days_quiet=quiet,
            )
        )
    return sorted(found, key=lambda row: (-(row.days_quiet or 0), row.sku))
