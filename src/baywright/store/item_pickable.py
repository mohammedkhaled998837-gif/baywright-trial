"""
How much of each item's stock a picker can actually reach.

The on-hand page adds up every movement, so stock sitting in the receiving bay counts the
same as stock on a pick face. It is not the same: one is a walk and a scan, the other is a
pallet nobody has put away, and a pick list built on the total sends a picker to a place the
item is not.

So this splits each item's stock by the kind of place holding it and shows the pickable
share. An item whose stock is all in receiving is not out of stock and not pickable, which
is the state worth seeing before the orders are promised.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items

MAX_ROWS: Final[int] = 500
PICK: Final[str] = "pick"


@dataclass(frozen=True, slots=True)
class Pickable:
    """One item: how much of it is held, and how much of that is on a pick face."""

    sku: str
    name: str
    held: Quantity
    pickable: Quantity

    @property
    def stuck(self) -> Quantity:
        """How much of it is held somewhere a picker cannot take it from."""
        return self.held - self.pickable

    @property
    def share(self) -> float:
        """What fraction of the held stock is pickable."""
        return self.pickable.milli / self.held.milli if self.held.milli else 0.0

    @property
    def blocked(self) -> bool:
        """Whether the item is held with none of it reachable."""
        return self.held.milli > 0 and self.pickable.milli == 0


@dataclass(frozen=True, slots=True)
class PickableReport:
    """Every item holding stock, the least pickable first."""

    items: list[Pickable]

    @property
    def blocked(self) -> int:
        """How many items are held with nothing pickable."""
        return sum(1 for item in self.items if item.blocked)


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> PickableReport:
    """Read each item's held stock and how much of it sits on a pick face."""
    rows = tx.query_all(
        "SELECT m.item_id AS item_id, loc.kind AS kind, SUM(m.quantity_milli) AS total "
        "FROM stock_move m JOIN location loc ON loc.id = m.location_id "
        "GROUP BY m.item_id, loc.kind",
        (),
    )
    held: dict[str, int] = {}
    pickable: dict[str, int] = {}
    for row in rows:
        item_id = str(row["item_id"])
        total = int(row["total"])
        held[item_id] = held.get(item_id, 0) + total
        if str(row["kind"]) == PICK:
            pickable[item_id] = pickable.get(item_id, 0) + total
    skus = items.skus_by_id(tx, limit=limit)
    names = {item.id: item.name for item in items.list_items(tx, limit=limit)}
    found = [
        Pickable(
            sku=skus.get(item_id, item_id),
            name=names.get(item_id, ""),
            held=Quantity(total),
            pickable=Quantity(pickable.get(item_id, 0)),
        )
        for item_id, total in held.items()
        if total
    ]
    found.sort(key=lambda item: (item.share, item.sku))
    return PickableReport(items=found)
