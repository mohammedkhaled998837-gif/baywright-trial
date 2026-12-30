"""
Where one item's stock sits right now, place by place.

The on-hand page answers how much of an item there is; a picker needs the other half, which
is where. The same quantity in one bay is a short walk and in six bays is six walks, and the
difference only shows when the places are listed next to the quantity in each.

Only places holding something are listed. A row of zero is not a place the stock is, and a
page of empty shelves hides the two that matter.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items

MAX_ROWS: Final[int] = 500

HELD: Final[str] = (
    "SELECT loc.code AS code, loc.kind AS kind, SUM(m.quantity_milli) AS total, "
    "COUNT(DISTINCT m.lot_id) AS lots "
    "FROM stock_move m JOIN location loc ON loc.id = m.location_id "
    "WHERE m.item_id = ? "
    "GROUP BY loc.code, loc.kind HAVING SUM(m.quantity_milli) <> 0 "
    "ORDER BY loc.code"
)


@dataclass(frozen=True, slots=True)
class ItemPlace:
    """One place holding an item: its code, its kind, the quantity and how many lots."""

    code: str
    kind: str
    quantity: Quantity
    lots: int


@dataclass(frozen=True, slots=True)
class ItemPlaces:
    """One item and the places its stock is in."""

    sku: str
    name: str
    places: list[ItemPlace]

    @property
    def quantity(self) -> Quantity:
        """How much of the item the ledger holds in places."""
        total = Quantity.zero()
        for place in self.places:
            total = total + place.quantity
        return total

    @property
    def pickable(self) -> Quantity:
        """How much of it sits in a place a picker can reach."""
        total = Quantity.zero()
        for place in self.places:
            if place.kind == "pick":
                total = total + place.quantity
        return total

    @property
    def spread(self) -> int:
        """How many places hold some of it."""
        return len(self.places)


def places(tx: Transaction, *, sku: str) -> ItemPlaces:
    """Read where one item's stock sits."""
    found = items.require_by_sku(tx, sku)
    rows = tx.query_all(HELD, (found.id,))
    return ItemPlaces(
        sku=found.sku,
        name=found.name,
        places=[
            ItemPlace(
                code=str(row["code"]),
                kind=str(row["kind"]),
                quantity=Quantity(int(row["total"])),
                lots=int(row["lots"]),
            )
            for row in rows
        ],
    )
