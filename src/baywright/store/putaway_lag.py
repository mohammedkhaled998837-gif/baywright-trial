"""
How long received stock waited before it was put away.

Posting a receipt puts stock in the building; putting it away puts it on a shelf where a
picker can find it. Between the two the stock exists and cannot be picked, so a long wait is
work sitting on the floor, and a receipt with no placement at all is stock that may never
become pickable.

The wait is measured from the posting to the first placement of any of that receipt's lots,
in whole minutes, so a receipt put away during the same shift reads as a small number and
one left overnight reads as hours. A receipt whose stock was never placed carries no wait at
all and is counted separately, because averaging a missing placement as zero would hide it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.clock import from_text
from baywright.db.connection import Transaction
from baywright.store import receiving

MAX_ROWS: Final[int] = 500

PLACED: Final[str] = (
    "SELECT MIN(m.occurred_at) AS placed_at "
    "FROM stock_move m "
    "JOIN lot l ON l.id = m.lot_id "
    "JOIN receipt_line rl ON rl.receipt_id = ? AND rl.item_id = l.item_id AND rl.lot_code = l.code "
    "WHERE m.reference_type = 'putaway'"
)


@dataclass(frozen=True, slots=True)
class LagRow:
    """One posted receipt, when it was posted and when its stock first reached a shelf."""

    number: str
    posted_at: datetime
    placed_at: datetime | None

    @property
    def placed(self) -> bool:
        """Whether any of the receipt's stock has been put away."""
        return self.placed_at is not None

    @property
    def minutes(self) -> int | None:
        """The wait in whole minutes, or nothing when the stock was never placed."""
        if self.placed_at is None:
            return None
        return max(int((self.placed_at - self.posted_at).total_seconds() // 60), 0)


@dataclass(frozen=True, slots=True)
class LagReport:
    """Every posted receipt's wait, longest first, with the unplaced ones after them."""

    checked: int
    rows: list[LagRow]

    @property
    def unplaced(self) -> int:
        """How many receipts have stock that was never put away."""
        return sum(1 for row in self.rows if not row.placed)

    @property
    def waits(self) -> list[int]:
        """The waits that exist, in minutes."""
        return [row.minutes for row in self.rows if row.minutes is not None]

    @property
    def longest(self) -> int | None:
        """The longest wait in minutes, if anything was placed."""
        waits = self.waits
        if not waits:
            return None
        return max(waits)


def report(tx: Transaction, *, limit: int = MAX_ROWS, unplaced_only: bool = False) -> LagReport:
    """Read the wait between posting each receipt and putting its stock away."""
    rows: list[LagRow] = []
    for receipt in receiving.list_receipts(tx, limit=limit):
        posted_at = receipt.posted_at
        if posted_at is None:
            continue
        found = tx.query_one(PLACED, (receipt.id,))
        placed_at = None
        if found is not None and found["placed_at"] is not None:
            placed_at = from_text(str(found["placed_at"]))
        rows.append(LagRow(number=receipt.number, posted_at=posted_at, placed_at=placed_at))
    if unplaced_only:
        rows = [row for row in rows if not row.placed]
    rows.sort(key=lambda row: -1 if row.minutes is None else row.minutes, reverse=True)
    return LagReport(checked=len(rows), rows=rows)
