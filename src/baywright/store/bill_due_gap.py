"""How many days each customer actually gets between the end of a period and the day they owe.

A customer page records the terms somebody agreed; it does not record the terms the bills were
issued on. A customer on thirty days whose bills are due three days after the period ends is a
customer being chased on terms nobody agreed, and the difference is in the bills themselves: the
period they cover and the day they fall due.

The gap is measured from the day the period ended, because that is the day the work stopped. A bill
with no due day is not a row: it has no gap, and it is the one thing on this page worth chasing
first.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CustomerTerms:
    """One customer: the gaps their bills were issued on, and what an average one is."""

    customer: str
    bills: int
    total_days: int
    shortest: int

    @property
    def average_days(self) -> int:
        """What one of those bills allowed on average, to the nearest day."""
        if self.bills == 0:
            return 0
        whole, remainder = divmod(self.total_days, self.bills)
        return whole + 1 if remainder * 2 >= self.bills else whole


def by_customer(tx: Transaction) -> list[CustomerTerms]:
    """Each customer with a bill that falls due, the shortest gap first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None or invoice.due_on is None:
            continue
        customer = invoice.customer_code or invoice.customer_id or "unknown"
        due = date.fromisoformat(invoice.due_on)
        days = (due - invoice.period_end).days
        row = running.setdefault(customer, [0, 0, days])
        row[0] += 1
        row[1] += days
        row[2] = min(row[2], days)
    found = [
        CustomerTerms(customer=customer, bills=counts[0], total_days=counts[1], shortest=counts[2])
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (row.average_days, row.customer))


def without_due_day(tx: Transaction) -> int:
    """How many live bills carry no due day at all."""
    return sum(
        1
        for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
        if invoice.voided_at is None and invoice.due_on is None
    )
