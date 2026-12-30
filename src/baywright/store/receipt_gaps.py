"""
Posted receipts whose ledger does not match what their lines claim.

A posted receipt has moved stock, and the lines say how much it should have moved. Usually
the two agree to the milli-unit. When they do not, the shelf and the paperwork have parted
company: stock was posted twice, a line was added after posting, or a movement was written
against the receipt by hand.

Only posted receipts are checked, because a draft has moved nothing yet and a cancelled one
moved nothing at all. The gap is reported as the difference the ledger carries, so a
shortage and an excess read the same way as one number that is not zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, partners, receiving

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ReceiptGap:
    """One receipt whose ledger does not carry what its lines claim."""

    number: str
    sku: str
    claimed: Quantity
    moved: Quantity

    @property
    def gap(self) -> Quantity:
        """How much the ledger is short of, or over, what the lines claim."""
        return self.moved - self.claimed

    @property
    def short(self) -> bool:
        """Whether the ledger moved less than the lines claim."""
        return self.gap.milli < 0


@dataclass(frozen=True, slots=True)
class GapReport:
    """Every posted receipt with a gap, worst first."""

    checked: int
    gaps: list[ReceiptGap]

    @property
    def short(self) -> int:
        """How many of the gaps are shortages."""
        return sum(1 for gap in self.gaps if gap.short)


def _claimed(tx: Transaction, receipt_id: str) -> dict[str, int]:
    """What the receipt's lines claim, in milli-units, by item."""
    totals: dict[str, int] = {}
    for line in receiving.lines_of(tx, receipt_id):
        totals[line.item_id] = totals.get(line.item_id, 0) + line.quantity.milli
    return totals


def _moved(tx: Transaction, receipt_id: str) -> dict[str, int]:
    """What the ledger moved for the receipt, in milli-units, by item."""
    rows = tx.query_all(
        "SELECT item_id, SUM(quantity_milli) AS total FROM stock_move "
        "WHERE reference_type = 'receipt' AND reference_id = ? GROUP BY item_id",
        (receipt_id,),
    )
    return {str(row["item_id"]): int(row["total"]) for row in rows}


def report(tx: Transaction, *, limit: int = MAX_ROWS, supplier: str | None = None) -> GapReport:
    """Check every posted receipt's ledger against its lines, or one supplier's."""
    supplier_id = None
    if supplier is not None:
        supplier_id = partners.require_by_code(tx, supplier).id
    posted = [
        receipt
        for receipt in receiving.list_receipts(tx, limit=limit, supplier_id=supplier_id)
        if receipt.posted_at is not None
    ]
    skus = items.skus_by_id(tx, limit=limit)
    gaps: list[ReceiptGap] = []
    for receipt in posted:
        claimed = _claimed(tx, receipt.id)
        moved = _moved(tx, receipt.id)
        for item_id in sorted(set(claimed) | set(moved)):
            claim = Quantity(claimed.get(item_id, 0))
            record = Quantity(moved.get(item_id, 0))
            if claim == record:
                continue
            gaps.append(
                ReceiptGap(
                    number=receipt.number,
                    sku=skus.get(item_id, item_id),
                    claimed=claim,
                    moved=record,
                )
            )
    gaps.sort(key=lambda gap: abs(gap.gap.milli), reverse=True)
    return GapReport(checked=len(posted), gaps=gaps)
