"""What to buy: the items at or below the level somebody said to reorder at.

The level is a decision, recorded on the item; this page only compares it with the shelf.
Keeping the two apart matters, because a page that invented its own threshold would change
what the warehouse buys without anybody deciding to. An item with no level is listed
separately as undecided rather than treated as zero: nobody has said when to buy it, and
that is a different problem from a shelf that is nearly empty.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import RecordStatus
from baywright.store import items as item_store
from baywright.store import stock

MAX_ITEMS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ReorderRow:
    """One item measured against the level it should be reordered at."""

    sku: str
    name: str
    on_hand: Quantity
    point: Quantity

    @property
    def short(self) -> Quantity:
        """How far below the level the shelf is, which is what has to be bought."""
        return Quantity(max(self.point.milli - self.on_hand.milli, 0))


def _on_hand(tx: Transaction) -> dict[str, int]:
    """The stock per item, wherever it sits."""
    totals: dict[str, int] = {}
    for entry in stock.on_hand(tx, limit=MAX_ITEMS):
        totals[entry.item_id] = totals.get(entry.item_id, 0) + entry.quantity.milli
    return totals


def report(tx: Transaction) -> tuple[list[ReorderRow], list[str]]:
    """The items at or below their level, and the active items nobody has set one for."""
    held = _on_hand(tx)
    due: list[ReorderRow] = []
    undecided: list[str] = []
    for item in item_store.list_items(tx, limit=MAX_ITEMS):
        if item.status is not RecordStatus.ACTIVE:
            continue
        if item.reorder_point is None:
            undecided.append(item.sku)
            continue
        on_hand = Quantity(held.get(item.id, 0))
        if on_hand.milli > item.reorder_point.milli:
            continue
        due.append(
            ReorderRow(
                sku=item.sku,
                name=item.name,
                on_hand=on_hand,
                point=item.reorder_point,
            )
        )
    return (
        sorted(due, key=lambda row: (-row.short.milli, row.sku)),
        sorted(undecided),
    )
