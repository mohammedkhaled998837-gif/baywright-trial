"""How many times each item was touched, and what part of the handling it is.

An item page says where an item is; it does not say how often it has to be handled. An item moved
once a month is a pallet in a corner, and the same item moved forty times is the one every picker
walks to, which is the item worth putting nearest the door. The movements carry the item, so the
count is arithmetic over rows already on the record.

Every kind of movement counts, because every one of them is somebody lifting the item. The share is
of the movements, so the busiest item is visible against the whole month's handling.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import items, support

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class ItemMoves:
    """One item: how many movements touched it."""

    sku: str
    moves: int


def by_item(tx: Transaction) -> list[tuple[ItemMoves, int]]:
    """Each item that moved, the one touched most first, with its part of the handling."""
    support.check_page_size(MAX_ROWS)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    rows = tx.query_all(
        "SELECT item_id, COUNT(*) AS moves FROM stock_move GROUP BY item_id "
        "ORDER BY moves DESC, item_id LIMIT ?",
        (MAX_ROWS,),
    )
    whole = sum(int(row["moves"]) for row in rows)
    found = [
        ItemMoves(sku=skus.get(str(row["item_id"]), str(row["item_id"])), moves=int(row["moves"]))
        for row in rows
    ]
    return [(row, _share_of(row.moves, whole)) for row in found]


def _share_of(part: int, whole: int) -> int:
    """A count's part of a whole in basis points, rounded the way money is rounded here."""
    if whole == 0:
        return 0
    return (
        Money(part)
        .scaled(numerator=BASIS_POINTS, denominator=whole, rounding=Rounding.HALF_UP)
        .cents
    )
