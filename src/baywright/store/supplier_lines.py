"""
How many lines each supplier's receipts carried, and what an average arrival costs to book in.

A supplier page says what a supplier sent; it does not say whether a delivery arrives as one
truck of forty lines or as four trucks of ten. The second is four booking-in sessions and four
sets of paperwork for the same stock. The receipt lines carry the receipt and the receipt
carries the supplier, so the average is arithmetic over rows already on the record.

A supplier whose receipts carry no lines is still a supplier who sent something, and the average
is taken over the receipts that arrived, not over the lines that happened to be recorded.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SupplierLines:
    """One supplier: how many receipts arrived and how many lines they carried."""

    supplier: str
    receipts: int
    lines: int

    @property
    def average_lines(self) -> int:
        """How many lines one of their receipts carried on average, to the nearest line."""
        if self.receipts == 0:
            return 0
        whole, remainder = divmod(self.lines, self.receipts)
        return whole + 1 if remainder * 2 >= self.receipts else whole


def by_supplier(tx: Transaction) -> list[SupplierLines]:
    """Each supplier with a receipt, the one whose arrivals carry most lines first."""
    support.check_page_size(MAX_ROWS)
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    rows = tx.query_all(
        "SELECT r.supplier_id AS supplier_id, COUNT(DISTINCT r.id) AS receipts, "
        "COUNT(line.id) AS lines FROM receipt r "
        "LEFT JOIN receipt_line line ON line.receipt_id = r.id "
        "GROUP BY r.supplier_id",
    )
    found = [
        SupplierLines(
            supplier=codes.get(str(row["supplier_id"]), str(row["supplier_id"])),
            receipts=int(row["receipts"]),
            lines=int(row["lines"]),
        )
        for row in rows
    ]
    return sorted(found, key=lambda row: (-row.lines, row.supplier))
