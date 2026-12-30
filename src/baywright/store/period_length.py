"""How many days each customer's bills actually cover.

A bill states a period and the money on it, and the two are read as if the period were a month.
It is not always: a bill that covers eleven days because the customer came on late, or sixty
because a run was missed, carries a month's worth of rates over a different number of days. A
customer billed every eleven days is billed more often than one billed every thirty-one, and the
only place that shows is the length of the periods themselves.

The days are inclusive of both ends, because a period that starts and ends on the same day is one
day of storage and not none.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CustomerPeriods:
    """One customer's bills: how many, how long the periods were, and the longest."""

    customer: str
    bills: int
    total_days: int
    longest: int

    @property
    def average_days(self) -> int:
        """What one of those periods covers on average, rounded to the nearest day."""
        if self.bills == 0:
            return 0
        whole, remainder = divmod(self.total_days, self.bills)
        return whole + 1 if remainder * 2 >= self.bills else whole


def by_customer(tx: Transaction) -> list[CustomerPeriods]:
    """Each customer with a live bill, the one whose periods are longest first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        customer = invoice.customer_code or invoice.customer_id or "unknown"
        days = (invoice.period_end - invoice.period_start).days + 1
        row = running.setdefault(customer, [0, 0, 0])
        row[0] += 1
        row[1] += days
        row[2] = max(row[2], days)
    found = [
        CustomerPeriods(customer=customer, bills=counts[0], total_days=counts[1], longest=counts[2])
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.average_days, row.customer))
