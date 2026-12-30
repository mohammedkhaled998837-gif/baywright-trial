"""
Live bills that carry a single line.

A bill of one line is usually a correction somebody posted by hand rather than a period
priced by the book: a single handling charge, one storage month, a rate fixed after the
fact. That is legitimate, and it is also what a bill looks like when the period it claims to
cover was never priced, so the one line is worth reading rather than trusting.

Every live bill with exactly one line is listed, the one carrying most money first.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import invoicing, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SingleLineBill:
    """One live bill with a single line: its number, its period and what it carries."""

    number: str
    period: str
    total: Money


def bills_with_one_line(tx: Transaction) -> list[SingleLineBill]:
    """Every live bill with exactly one line, the one carrying most money first."""
    support.check_page_size(MAX_ROWS)
    counts = {
        str(row["invoice_id"]): int(row["lines"])
        for row in tx.query_all(
            "SELECT invoice_id, COUNT(*) AS lines FROM invoice_line GROUP BY invoice_id"
        )
    }
    found = [
        SingleLineBill(
            number=invoice.number,
            period=f"{invoice.period_start.isoformat()}..{invoice.period_end.isoformat()}",
            total=invoice.total,
        )
        for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
        if invoice.voided_at is None and counts.get(invoice.id) == 1
    ]
    return sorted(found, key=lambda bill: (-bill.total.cents, bill.number))
