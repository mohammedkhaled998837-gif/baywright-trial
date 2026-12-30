"""
Live bills that came to nothing at all.

A bill for zero is never something somebody meant to send. It happens when a period was priced
before the work was booked, when the charges were moved to another bill, or when a run was
started twice and the second found nothing to charge. It is invisible in a billing total,
because zero adds nothing, and obvious in a list of the bills that came to nothing.

Only live bills are listed. A voided bill for zero has already been unsaid, and a disputed one
is being argued about somewhere else.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ZeroBill:
    """One live bill that came to nothing: who it went to and which days it covered."""

    customer: str
    number: str
    period: str
    lines: int


def bills(tx: Transaction) -> list[ZeroBill]:
    """Every live bill whose total is zero, the one with most lines first."""
    found = [
        ZeroBill(
            customer=invoice.customer_code or invoice.customer_id or "unknown",
            number=invoice.number,
            period=f"{invoice.period_start.isoformat()}..{invoice.period_end.isoformat()}",
            lines=invoice.line_count,
        )
        for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
        if invoice.voided_at is None and invoice.total.cents == 0
    ]
    return sorted(found, key=lambda bill: (-bill.lines, bill.number))
