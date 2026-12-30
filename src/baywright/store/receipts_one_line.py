"""
Posted receipts that carry a single line.

A receipt of one line is a delivery that cost as much to receive as any other: a door, a
signature, a putaway and an invoice to match, for one product. It is sometimes exactly what
was ordered, and it is often what a split delivery looks like when a supplier ships what
they have, so the page is a reading list rather than a fault.

Every posted receipt with exactly one line is listed, the newest first, with what that line
carried.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import partners, receiving, support, warehouse

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SingleLineReceipt:
    """One posted receipt with a single line: its number, supplier, units and posted day."""

    number: str
    supplier: str
    units: Quantity
    posted_on: str


def receipts_with_one_line(tx: Transaction) -> list[SingleLineReceipt]:
    """Every posted receipt with exactly one line, the newest first."""
    support.check_page_size(MAX_ROWS)
    counts = {
        str(row["receipt_id"]): (int(row["lines"]), int(row["units"]))
        for row in tx.query_all(
            "SELECT receipt_id, COUNT(*) AS lines, SUM(quantity_milli) AS units "
            "FROM receipt_line GROUP BY receipt_id"
        )
    }
    offset = warehouse.offset_hours(tx)
    codes = partners.codes_by_id(tx, limit=MAX_ROWS)
    found = [
        SingleLineReceipt(
            number=receipt.number,
            supplier=codes.get(receipt.supplier_id, receipt.supplier_id),
            units=Quantity(counts[receipt.id][1]),
            posted_on=(
                day_of(receipt.posted_at, offset_hours=offset).isoformat()
                if receipt.posted_at
                else ""
            ),
        )
        for receipt in receiving.list_receipts(tx, limit=MAX_ROWS)
        if receipt.posted_at is not None and counts.get(receipt.id, (0, 0))[0] == 1
    ]
    return sorted(found, key=lambda row: (row.posted_on, row.number), reverse=True)
