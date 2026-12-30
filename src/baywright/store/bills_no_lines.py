"""Live bills that carry no lines.

A bill with no lines is a number with nothing behind it: the total is whatever the header says, no
line can be traced to a rate or a period, and a customer asking what they are paying for cannot be
answered from the book. It happens when a bill is written from a period that priced nothing, when a
bill's lines are voided one by one, and when an import wrote the header and not the lines.

Only live bills are listed. A voided bill with no lines has already been unsaid.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class LineLessBill:
    """One live bill with no lines: its number, its period and what it claims."""

    number: str
    period: str
    total: Money


def bills(tx: Transaction) -> list[LineLessBill]:
    """Every live bill with no lines, the one claiming most money first."""
    with_lines = {
        str(row["invoice_id"])
        for row in tx.query_all("SELECT DISTINCT invoice_id FROM invoice_line")
    }
    found = [
        LineLessBill(
            number=invoice.number,
            period=f"{invoice.period_start.isoformat()}..{invoice.period_end.isoformat()}",
            total=invoice.total,
        )
        for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
        if invoice.voided_at is None and invoice.id not in with_lines
    ]
    return sorted(found, key=lambda bill: (-bill.total.cents, bill.number))


def money(tx: Transaction) -> Money:
    """What all the bills with no lines claim together."""
    return Money(sum(bill.total.cents for bill in bills(tx)))
