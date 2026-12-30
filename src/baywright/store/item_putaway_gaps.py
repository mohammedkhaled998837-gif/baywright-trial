"""
Items whose received stock never reached a shelf, added up per item.

The worklist is a list of lines, which is what somebody with a pallet truck needs. A buyer
or a warehouse manager needs the other view: which item is it that keeps arriving and never
getting put away, because that is either a slotting problem or an item nobody has decided
where to keep.

Only stock that was received and not placed counts. Stock that was never received is a
purchasing question and does not appear here at all.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, receiving

MAX_ROWS: Final[int] = 500

RECEIVED: Final[str] = (
    "SELECT m.item_id AS item_id, SUM(m.quantity_milli) AS total FROM stock_move m "
    "WHERE m.reference_type = 'receipt' GROUP BY m.item_id"
)

PLACED: Final[str] = (
    "SELECT l.item_id AS item_id, SUM(m.quantity_milli) AS total "
    "FROM stock_move m JOIN lot l ON l.id = m.lot_id "
    "WHERE m.reference_type = 'putaway' AND m.quantity_milli > 0 GROUP BY l.item_id"
)


@dataclass(frozen=True, slots=True)
class ItemGap:
    """One item: what arrived and how much of it is still not on a shelf."""

    sku: str
    received: Quantity
    placed: Quantity

    @property
    def waiting(self) -> Quantity:
        """How much of what arrived has not been put away."""
        if self.placed >= self.received:
            return Quantity.zero()
        return self.received - self.placed


@dataclass(frozen=True, slots=True)
class ItemGapReport:
    """Every item with stock waiting, the most waiting first."""

    checked: int
    items: list[ItemGap]

    @property
    def waiting(self) -> Quantity:
        """How much stock in total never reached a shelf."""
        total = Quantity.zero()
        for item in self.items:
            total = total + item.waiting
        return total


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> ItemGapReport:
    """Read the received and placed quantities per item."""
    checked = sum(1 for receipt in receiving.list_receipts(tx, limit=limit) if receipt.posted_at)
    received = {str(row["item_id"]): int(row["total"]) for row in tx.query_all(RECEIVED, ())}
    placed = {str(row["item_id"]): int(row["total"]) for row in tx.query_all(PLACED, ())}
    skus = items.skus_by_id(tx, limit=limit)
    found: list[ItemGap] = []
    for item_id, arrived in received.items():
        gap = ItemGap(
            sku=skus.get(item_id, item_id),
            received=Quantity(arrived),
            placed=Quantity(placed.get(item_id, 0)),
        )
        if gap.waiting.milli > 0:
            found.append(gap)
    found.sort(key=lambda gap: (-gap.waiting.milli, gap.sku))
    return ItemGapReport(checked=checked, items=found)
