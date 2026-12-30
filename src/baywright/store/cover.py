"""How long the stock lasts: what is on the shelf against the rate it is leaving at.

A quantity on its own says nothing about whether to reorder. Ten of something that ships
fifty a week is a problem by Thursday; ten of something that ships one a month is a year of
cover. So this divides what is on hand by the rate the item actually left at over the last
few weeks - the shipments in the ledger, not a forecast somebody typed - and puts the answer
in days.

Two cases are named rather than given a number. An item with stock but no shipments in the
window has no measurable rate, so it is reported as still stock instead of dividing by zero
and claiming an infinity of cover; an item with shipments and nothing on the shelf is out,
which is the most urgent row on the page and would otherwise be a zero nobody reads.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import MoveKind, RecordStatus
from baywright.store import items as item_store
from baywright.store import stock

MAX_ITEMS: Final[int] = 500

DEFAULT_WINDOW_DAYS: Final[int] = 28


@dataclass(frozen=True, slots=True)
class CoverRow:
    """One item's cover: what is on the shelf and how fast it is leaving."""

    sku: str
    name: str
    on_hand: Quantity
    shipped: Quantity
    days_of_cover: float | None
    out: bool
    window_days: int = DEFAULT_WINDOW_DAYS

    @property
    def thin(self) -> bool:
        """Whether the item will run out inside the window it was measured over."""
        return self.days_of_cover is not None and self.days_of_cover < self.window_days


def _shipped(tx: Transaction, *, since: date, until: date) -> dict[str, int]:
    """The quantity shipped per item inside the window, keyed by item id.

    A move out of stock is stored negative, so the sum is negated: the page talks about
    what left, not about the sign the ledger happens to carry.
    """
    rows = tx.query_all(
        "SELECT item_id, -SUM(quantity_milli) AS shipped FROM stock_move "
        "WHERE kind = ? AND occurred_at >= ? AND occurred_at < ? GROUP BY item_id",
        (MoveKind.SHIPMENT.value, since.isoformat(), until.isoformat()),
    )
    return {str(row["item_id"]): int(row["shipped"]) for row in rows}


def report(
    tx: Transaction, *, as_of: date, window_days: int = DEFAULT_WINDOW_DAYS
) -> list[CoverRow]:
    """Every active item, the ones about to run out first."""
    if window_days < 1:
        raise ValueError("the window has to be at least a day")
    since = as_of - timedelta(days=window_days)
    shipped = _shipped(tx, since=since, until=as_of + timedelta(days=1))
    on_hand: dict[str, int] = {}
    for entry in stock.on_hand(tx, limit=MAX_ITEMS):
        on_hand[entry.item_id] = on_hand.get(entry.item_id, 0) + entry.quantity.milli
    rows: list[CoverRow] = []
    for item in item_store.list_items(tx, limit=MAX_ITEMS):
        if item.status is not RecordStatus.ACTIVE:
            continue
        held = on_hand.get(item.id, 0)
        gone = shipped.get(item.id, 0)
        cover = None if gone <= 0 else (held / gone) * window_days
        rows.append(
            CoverRow(
                sku=item.sku,
                name=item.name,
                on_hand=Quantity(held),
                shipped=Quantity(gone),
                days_of_cover=cover,
                out=held <= 0 and gone > 0,
                window_days=window_days,
            )
        )
    return sorted(
        rows,
        key=lambda row: (
            not row.out,
            row.days_of_cover is None,
            row.days_of_cover if row.days_of_cover is not None else 0.0,
            row.sku,
        ),
    )
