"""
Whether an open order can actually be picked from where the stock is.

An order line says what the customer wants; the shelf says what a picker can reach. Those
are different numbers whenever stock is sitting in receiving, and the gap is discovered at
the pick face, after the order has been promised.

So each line is checked against the stock on pick faces: what it needs, what is reachable,
and what is missing. An order that is short is short now, before the van is booked, which is
the only moment the answer is worth anything.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, orders

MAX_ROWS: Final[int] = 500

PICKABLE: Final[str] = (
    "SELECT COALESCE(SUM(m.quantity_milli), 0) AS total "
    "FROM stock_move m JOIN location loc ON loc.id = m.location_id "
    "WHERE m.item_id = ? AND loc.kind = 'pick'"
)


@dataclass(frozen=True, slots=True)
class PickCheck:
    """One order line against the stock a picker can reach."""

    line_no: int
    sku: str
    needed: Quantity
    pickable: Quantity

    @property
    def short(self) -> Quantity:
        """How much of the line cannot be picked from a pick face."""
        if self.pickable >= self.needed:
            return Quantity.zero()
        return self.needed - self.pickable

    @property
    def ready(self) -> bool:
        """Whether the line can be picked in full."""
        return self.short.milli == 0


@dataclass(frozen=True, slots=True)
class PickableOrder:
    """One order and every line checked against the pick faces."""

    number: str
    status: str
    lines: list[PickCheck]

    @property
    def ready(self) -> bool:
        """Whether every line can be picked in full."""
        return all(line.ready for line in self.lines)

    @property
    def short(self) -> int:
        """How many lines cannot be picked in full."""
        return sum(1 for line in self.lines if not line.ready)


def check(tx: Transaction, *, number: str) -> PickableOrder:
    """Check one order's lines against the stock on pick faces."""
    found = orders.require_by_number(tx, number)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    lines: list[PickCheck] = []
    for line in orders.lines_of(tx, found.id):
        pickable = sum(int(row["total"]) for row in tx.query_all(PICKABLE, (line.item_id,)))
        lines.append(
            PickCheck(
                line_no=line.line_no,
                sku=skus.get(line.item_id, line.item_id),
                needed=line.quantity,
                pickable=Quantity(pickable),
            )
        )
    return PickableOrder(number=found.number, status=found.status.value, lines=lines)
