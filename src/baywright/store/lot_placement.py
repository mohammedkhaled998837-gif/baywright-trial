"""
Where one lot's stock sits, and how much of it never left the receiving bay.

A lot is the unit a warehouse argues about: this pallet, this date code, this quantity. The
lot page says how much the ledger holds; it does not say where the pallet is or whether any
of it is still standing where the lorry left it. Both are what somebody holding a picking
list needs before walking.

The stock is read from the ledger by place, and the unplaced part is what has not been put
away, which is the same pair of movements the putaway pages read: a placement leaves the
receiving place and arrives on a shelf, and only the arrival is stock somebody can pick.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, lots

MAX_ROWS: Final[int] = 500

HELD: Final[str] = (
    "SELECT loc.code AS code, SUM(m.quantity_milli) AS total "
    "FROM stock_move m JOIN location loc ON loc.id = m.location_id "
    "WHERE m.lot_id = ? GROUP BY loc.code HAVING SUM(m.quantity_milli) <> 0 "
    "ORDER BY loc.code"
)

AWAITING: Final[str] = (
    "SELECT COALESCE(SUM(CASE WHEN m.reference_type = 'receipt' THEN m.quantity_milli "
    "WHEN m.reference_type = 'putaway' AND m.quantity_milli > 0 THEN -m.quantity_milli END), 0) "
    "AS total FROM stock_move m WHERE m.lot_id = ?"
)


@dataclass(frozen=True, slots=True)
class Place:
    """One place and how much of the lot sits in it."""

    code: str
    quantity: Quantity


@dataclass(frozen=True, slots=True)
class Placement:
    """One lot, the places holding it and how much of it reached a shelf at all."""

    code: str
    sku: str
    status: str
    places: list[Place]
    placed: Quantity
    received: Quantity

    @property
    def here(self) -> Quantity:
        """How much of the lot the ledger holds across every place."""
        total = Quantity.zero()
        for place in self.places:
            total = total + place.quantity
        return total

    @property
    def awaiting(self) -> Quantity:
        """How much of the lot was received and never put on a shelf."""
        if self.placed >= self.received:
            return Quantity.zero()
        return self.received - self.placed

    @property
    def shelves(self) -> list[str]:
        """The places that are shelves rather than receiving or staging."""
        return [place.code for place in self.places if not place.code.startswith(("RECV", "STAGE"))]


def placement(tx: Transaction, *, code: str) -> Placement:
    """Read where one lot's stock sits and how much of it was never placed."""
    found = lots.resolve(tx, code)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    rows = tx.query_all(HELD, (found.id,))
    placed = sum(
        int(row["total"])
        for row in tx.query_all(
            "SELECT COALESCE(SUM(quantity_milli), 0) AS total FROM stock_move "
            "WHERE reference_type = 'putaway' AND lot_id = ? AND quantity_milli > 0",
            (found.id,),
        )
    )
    awaited = sum(int(row["total"]) for row in tx.query_all(AWAITING, (found.id,)))
    return Placement(
        code=found.code,
        sku=skus.get(found.item_id, found.item_id),
        status=found.status.value,
        places=[Place(code=str(row["code"]), quantity=Quantity(int(row["total"]))) for row in rows],
        placed=Quantity(placed),
        received=Quantity(placed + max(awaited, 0)),
    )
