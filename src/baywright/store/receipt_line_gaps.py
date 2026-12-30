"""
Posted receipt lines whose own stock movement does not carry what the line claims.

The receipt page compares a receipt with its ledger as a whole, which is the right question
when the total is wrong and the wrong one when the total is right for the wrong reasons: two
lines that moved each other's quantity cancel out and the page says the receipt balances.

So this reads each line on its own and asks what its lot actually moved. A line with a lot
that moved nothing is a line that was never received; a line whose lot moved a different
quantity is a line where the pallet and the paperwork disagree about the same pallet.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, receiving

MAX_ROWS: Final[int] = 500

BY_LOT: Final[str] = (
    "SELECT COALESCE(SUM(m.quantity_milli), 0) AS total FROM stock_move m "
    "WHERE m.reference_type = 'receipt' AND m.reference_id = ? AND m.lot_id = ?"
)

BY_ITEM: Final[str] = (
    "SELECT COALESCE(SUM(m.quantity_milli), 0) AS total FROM stock_move m "
    "WHERE m.reference_type = 'receipt' AND m.reference_id = ? AND m.item_id = ? "
    "AND m.lot_id IS NULL"
)


@dataclass(frozen=True, slots=True)
class LineGap:
    """One posted receipt line whose own movement does not carry what it claims."""

    number: str
    line_no: int
    sku: str
    lot_code: str | None
    claimed: Quantity
    moved: Quantity

    @property
    def gap(self) -> Quantity:
        """How much the line's own movement is short of, or over, what it claims."""
        return self.moved - self.claimed


@dataclass(frozen=True, slots=True)
class LineGapReport:
    """Every posted line with a gap, receipt by receipt."""

    lines_checked: int
    gaps: list[LineGap]

    @property
    def short(self) -> int:
        """How many of the gaps are shortages."""
        return sum(1 for gap in self.gaps if gap.gap.milli < 0)


def _lot_milli(tx: Transaction, receipt_id: str, line: receiving.ReceiptLine) -> int:
    """How much the ledger moved for one line's own lot, or for its item when it carries none."""
    if line.lot_code is None:
        rows = tx.query_all(BY_ITEM, (receipt_id, line.item_id))
    else:
        found = tx.query_one(
            "SELECT id FROM lot WHERE item_id = ? AND code = ?", (line.item_id, line.lot_code)
        )
        if found is None:
            return 0
        rows = tx.query_all(BY_LOT, (receipt_id, str(found["id"])))
    return sum(int(row["total"]) for row in rows)


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> LineGapReport:
    """Check every posted receipt line's own movement against what the line claims."""
    skus = items.skus_by_id(tx, limit=limit)
    checked = 0
    gaps: list[LineGap] = []
    for receipt in receiving.list_receipts(tx, limit=limit):
        if receipt.posted_at is None:
            continue
        for line in receiving.lines_of(tx, receipt.id):
            checked += 1
            moved = Quantity(_lot_milli(tx, receipt.id, line))
            if moved == line.quantity:
                continue
            gaps.append(
                LineGap(
                    number=receipt.number,
                    line_no=line.line_no,
                    sku=skus.get(line.item_id, line.item_id),
                    lot_code=line.lot_code,
                    claimed=line.quantity,
                    moved=moved,
                )
            )
    return LineGapReport(lines_checked=checked, gaps=gaps)
