"""
How many kinds of item each receipt carried, month by month.

A receipt line count says how much was booked in; it does not say whether one item arrived forty
times or forty items arrived once each. The second is forty labels, forty putaway decisions and
forty places to find, and the two are the same number of lines. The receipt lines carry the
item, so the count of kinds is arithmetic over rows already on the record.

The month is the month the receipt was created in, which is when the stock arrived. A receipt
with one line carries one kind, and a receipt with no lines carries none.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ReceiptKinds:
    """One month of arrivals: how many receipts, how many kinds in all, and the average."""

    month: str
    receipts: int
    kinds: int

    @property
    def average_kinds(self) -> int:
        """How many kinds one receipt of that month carried on average, to the nearest kind."""
        if self.receipts == 0:
            return 0
        whole, remainder = divmod(self.kinds, self.receipts)
        return whole + 1 if remainder * 2 >= self.receipts else whole


def by_month(tx: Transaction) -> list[ReceiptKinds]:
    """Every month with a receipt in it, oldest month first."""
    support.check_page_size(MAX_ROWS)
    rows = tx.query_all(
        "SELECT r.created_at AS created_at, "
        "(SELECT COUNT(DISTINCT line.item_id) FROM receipt_line line "
        "WHERE line.receipt_id = r.id) AS kinds "
        "FROM receipt r",
    )
    running: dict[str, list[int]] = {}
    for row in rows:
        month = str(row["created_at"])[:7]
        entry = running.setdefault(month, [0, 0])
        entry[0] += 1
        entry[1] += int(row["kinds"])
    return [
        ReceiptKinds(month=month, receipts=counts[0], kinds=counts[1])
        for month, counts in sorted(running.items())
    ]
