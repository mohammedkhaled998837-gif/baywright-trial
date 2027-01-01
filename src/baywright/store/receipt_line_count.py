"""How many lines each receipt carries, month by month.

A receipt page says how many arrived; it does not say how much work each arrival was. A truck of
forty lines is a morning of booking in and a truck of one line is a minute, and the two are the same
receipt in a count. The receipt lines are on the record, so the average is arithmetic over them.

The month is the month the receipt was created in, which is when the stock arrived. A receipt with
no lines is still a receipt and still counted, because somebody had to open it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import document_counts

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ReceiptLines:
    """One month of arrivals: how many receipts, how many lines, and the average."""

    month: str
    receipts: int
    lines: int

    @property
    def average_lines(self) -> int:
        """How many lines one receipt of that month carried on average, to the nearest line."""
        return document_counts.average(self.lines, self.receipts)


def by_month(tx: Transaction) -> list[ReceiptLines]:
    """Every month with a receipt in it, oldest month first."""
    rows = tx.query_all(
        "SELECT r.created_at AS created_at, "
        "(SELECT COUNT(*) FROM receipt_line line WHERE line.receipt_id = r.id) AS lines "
        "FROM receipt r",
    )
    return document_counts.monthly(rows, "lines", ReceiptLines)
