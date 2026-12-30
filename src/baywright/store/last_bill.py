"""How long each customer has gone without a bill, measured against the newest bill in the book.

A customer who was billed every month and stopped is the one a warehouse loses quietly: nothing
fails, no bill goes unpaid, and the revenue simply does not arrive. A last-payment page shows the
customers who stopped paying; this one shows the customers who stopped being billed, which is the
earlier and cheaper warning. The measure is the gap between the customer's newest bill and the
newest bill in the whole book, so it needs no clock and cannot change because the page was read on
a different day.

A voided bill does not count as being billed: the customer was billed and the bill was unsaid, so
the silence started before it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CustomerSilence:
    """One customer: the last day billed, and how far behind the newest bill that is."""

    customer: str
    last_billed: date
    days_behind: int


def by_customer(tx: Transaction) -> list[CustomerSilence]:
    """Each customer with a live bill, the one silent longest first."""
    newest: date | None = None
    last: dict[str, date] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        customer = invoice.customer_code or invoice.customer_id or "unknown"
        end = invoice.period_end
        if newest is None or end > newest:
            newest = end
        if customer not in last or end > last[customer]:
            last[customer] = end
    if newest is None:
        return []
    found = [
        CustomerSilence(customer=customer, last_billed=end, days_behind=(newest - end).days)
        for customer, end in last.items()
    ]
    return sorted(found, key=lambda row: (-row.days_behind, row.customer))
