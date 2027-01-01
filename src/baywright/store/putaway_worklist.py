"""
What is still standing on the floor waiting for a shelf.

A posted receipt is stock in the building, not stock on a shelf. Between the two the
quantity exists in the ledger and cannot be picked, and the paperwork says nothing about it:
the receipt reads posted, the shelf reads empty, and the difference is a pallet nobody has
walked past.

This lists the lines still to be placed, oldest receipt first, with what each line claims,
what has reached a shelf and what is left. A line placed in full is not on the list at all,
because a worklist that keeps finished work on it stops being read.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, receiving, warehouse
from baywright.store.history import historical

PLACED: Final[str] = (
    "SELECT COALESCE(SUM(m.quantity_milli), 0) AS placed "
    "FROM stock_move m "
    "JOIN lot l ON l.id = m.lot_id "
    "WHERE m.reference_type = 'putaway' AND m.quantity_milli > 0 "
    "AND l.item_id = ? AND l.code = ?"
)


@dataclass(frozen=True, slots=True)
class WorkLine:
    """One receipt line still waiting: what it claims, what is placed and what is left."""

    number: str
    posted_on: date
    sku: str
    lot_code: str | None
    claimed: Quantity
    placed: Quantity
    age_days: int

    @property
    def outstanding(self) -> Quantity:
        """How much of the line has not reached a shelf."""
        return self.claimed - self.placed


@dataclass(frozen=True, slots=True)
class Worklist:
    """Every line still to be placed, oldest receipt first."""

    receipts: int
    lines: list[WorkLine]

    @property
    def outstanding(self) -> Quantity:
        """How much stock in total is waiting."""
        total = Quantity.zero()
        for line in self.lines:
            total = total + line.outstanding
        return total

    @property
    def oldest(self) -> int | None:
        """The age in days of the oldest line waiting."""
        if not self.lines:
            return None
        return max(line.age_days for line in self.lines)


def _placed_milli(tx: Transaction, item_id: str, lot_code: str | None) -> int:
    """How much of one lot has already reached a shelf, in milli-units.

    A placement is written as a pair - out of the receiving place and into the shelf - so only the
    incoming half counts as stock that arrived somewhere.
    """
    return sum(int(row["placed"]) for row in tx.query_all(PLACED, (item_id, lot_code)))


@historical
def worklist(
    tx: Transaction, *, as_of: date, limit: int | None = None, sku: str | None = None
) -> Worklist:
    """Read every posted receipt line that has not been placed in full.

    ``sku`` narrows the list to one item, which is the question an operator holding the pallet
    asks: where does this one go, and how long has it been standing here.
    """
    offset = warehouse.offset_hours(tx)
    skus = items.skus_by_id(tx)
    lines: list[WorkLine] = []
    receipts = 0
    for receipt in receiving.list_receipts(tx, limit=limit):
        posted_at = receipt.posted_at
        if posted_at is None:
            continue
        receipts += 1
        for line in receiving.lines_of(tx, receipt.id):
            placed = Quantity(_placed_milli(tx, line.item_id, line.lot_code))
            if placed >= line.quantity:
                continue
            line_sku = skus.get(line.item_id, line.item_id)
            if sku is not None and line_sku != sku:
                continue
            posted_day = day_of(posted_at, offset_hours=offset)
            lines.append(
                WorkLine(
                    number=receipt.number,
                    posted_on=posted_day,
                    sku=line_sku,
                    lot_code=line.lot_code,
                    claimed=line.quantity,
                    placed=placed,
                    age_days=max((as_of - posted_day).days, 0),
                )
            )
    lines.sort(key=lambda line: (line.posted_on, line.number))
    return Worklist(receipts=receipts, lines=lines)
