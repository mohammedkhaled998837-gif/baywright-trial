"""
What to move from the bulk stock to a pick face, and how much.

A picker works from a pick face; the rest of the stock sits in bulk, which is the only kind
of place stock can be carried forward from. When the face holds less than the open orders
need, somebody has to walk to the back and carry it forward, and the size of that walk is
the number this page prints.

The demand is the open order lines, the reach is the pick faces, and the answer is the
difference when the difference is positive. An item with nothing in bulk cannot be fixed by
moving stock, so it is counted separately rather than given a quantity nobody can carry.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, orders

MAX_ROWS: Final[int] = 500
OPEN_STATUSES: Final[tuple[str, ...]] = ("draft", "open", "picked")
PICK: Final[str] = "pick"
BULK: Final[str] = "bulk"

BY_KIND: Final[str] = (
    "SELECT m.item_id AS item_id, loc.kind AS kind, SUM(m.quantity_milli) AS total "
    "FROM stock_move m JOIN location loc ON loc.id = m.location_id "
    "GROUP BY m.item_id, loc.kind"
)


@dataclass(frozen=True, slots=True)
class ReplenishRow:
    """One item: what the open orders need, what the pick face holds and what is behind it."""

    sku: str
    demand: Quantity
    pickable: Quantity
    bulk: Quantity

    @property
    def move(self) -> Quantity:
        """How much has to come forward to cover the open demand."""
        if self.pickable >= self.demand:
            return Quantity.zero()
        return self.demand - self.pickable

    @property
    def covered(self) -> bool:
        """Whether the bulk stock could cover the move."""
        return self.bulk >= self.move


@dataclass(frozen=True, slots=True)
class ReplenishReport:
    """Every item short on its pick face, the biggest move first."""

    rows: list[ReplenishRow]

    @property
    def move(self) -> Quantity:
        """How much stock has to be carried forward in total."""
        total = Quantity.zero()
        for row in self.rows:
            total = total + row.move
        return total

    @property
    def blocked(self) -> int:
        """How many items need more than the bulk holds."""
        return sum(1 for row in self.rows if not row.covered)


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> ReplenishReport:
    """Read the items whose pick face cannot cover the open orders."""
    demand: dict[str, int] = {}
    for order in orders.list_orders(tx, limit=limit):
        if order.status.value not in OPEN_STATUSES:
            continue
        for line in orders.lines_of(tx, order.id):
            demand[line.item_id] = demand.get(line.item_id, 0) + line.quantity.milli
    held: dict[str, dict[str, int]] = {}
    for row in tx.query_all(BY_KIND, ()):
        held.setdefault(str(row["item_id"]), {})[str(row["kind"])] = int(row["total"])
    skus = items.skus_by_id(tx, limit=limit)
    found: list[ReplenishRow] = []
    for item_id, wanted in demand.items():
        places = held.get(item_id, {})
        candidate = ReplenishRow(
            sku=skus.get(item_id, item_id),
            demand=Quantity(wanted),
            pickable=Quantity(places.get(PICK, 0)),
            bulk=Quantity(places.get(BULK, 0)),
        )
        if candidate.move.milli > 0:
            found.append(candidate)
    found.sort(key=lambda row: (-row.move.milli, row.sku))
    return ReplenishReport(rows=found)
