"""How fast the stock turns: what shipped in a window against what is being held.

The cover page says how long the current shelf lasts at the rate it is leaving. This asks the
other question, the one a warehouse manager is measured on: how many times over the period did
the whole holding pass through. One turn a year is a warehouse being used as a shed; twelve is a
warehouse doing its job.

The figure is the quantity shipped divided by the quantity held now, annualised from the window.
Holding now is not holding on average - a true average needs a stock history the ledger can be
read for, but a per-item one would mean replaying every move, and the point of this page is a
direction, not an audit. The window is stated on the page so nobody reads it as more than it is.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import MoveKind, RecordStatus
from baywright.store import items as item_store
from baywright.store import stock

MAX_ROWS: Final[int] = 500

DEFAULT_WINDOW_DAYS: Final[int] = 90


@dataclass(frozen=True, slots=True)
class TurnRow:
    """One item's turn: what left in the window against what is held."""

    sku: str
    name: str
    shipped: Quantity
    on_hand: Quantity
    turns: float | None


def _window(as_of: date, window_days: int) -> tuple[datetime, datetime]:
    """The half-open instant range the window covers, in UTC."""
    start = datetime.combine(as_of - timedelta(days=window_days), datetime.min.time(), timezone.utc)
    end = datetime.combine(as_of + timedelta(days=1), datetime.min.time(), timezone.utc)
    return start, end


def report(
    tx: Transaction, *, as_of: date, window_days: int = DEFAULT_WINDOW_DAYS
) -> list[TurnRow]:
    """Every active item holding stock, the slowest turn first."""
    if window_days < 1:
        raise ValueError("the window has to be at least a day")
    start, end = _window(as_of, window_days)
    rows = tx.query_all(
        "SELECT item_id, -SUM(quantity_milli) AS shipped FROM stock_move "
        "WHERE kind = ? AND occurred_at >= ? AND occurred_at < ? GROUP BY item_id",
        (MoveKind.SHIPMENT.value, start.isoformat(), end.isoformat()),
    )
    shipped = {str(row["item_id"]): int(row["shipped"]) for row in rows}
    held: dict[str, int] = {}
    for entry in stock.on_hand(tx, limit=MAX_ROWS):
        held[entry.item_id] = held.get(entry.item_id, 0) + entry.quantity.milli
    found: list[TurnRow] = []
    for item in item_store.list_items(tx, limit=MAX_ROWS):
        if item.status is not RecordStatus.ACTIVE:
            continue
        on_hand = held.get(item.id, 0)
        if on_hand <= 0:
            continue
        left = shipped.get(item.id, 0)
        annual = (left / on_hand) * (365 / window_days) if on_hand > 0 else None
        found.append(
            TurnRow(
                sku=item.sku,
                name=item.name,
                shipped=Quantity(left),
                on_hand=Quantity(on_hand),
                turns=None if annual is None else round(annual, 2),
            )
        )
    return sorted(
        found,
        key=lambda row: (row.turns if row.turns is not None else -1.0, row.sku),
    )
