"""How many bills each customer got each month, and what they came to.

A customer page says what a customer has been billed altogether, which is one number for the whole
relationship. It cannot say whether the bills are getting smaller, whether the customer was billed
every month or only twice, or whether a quiet month was a quiet customer or a missed run. The bills
carry the customer and the month their period ended in, so the answer is arithmetic over the bills
already on the record.

A voided bill is left out: it was billed and then unsaid, and a count that kept it would show work
nobody is owed for. The money is the bill's subtotal, before tax, because tax is the tax authority's
money and is not what the customer bought.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CustomerMonth:
    """One customer in one month: how many bills and what they came to."""

    customer: str
    month: str
    bills: int
    charged: Money

    @property
    def average(self) -> Money:
        """What one of those bills came to on average."""
        if self.bills == 0:
            return Money(0)
        return Money(self.charged.cents).scaled(
            numerator=1, denominator=self.bills, rounding=Rounding.HALF_UP
        )


def by_customer(tx: Transaction) -> list[CustomerMonth]:
    """Each customer's months with a live bill, the biggest month first within the customer."""
    running: dict[tuple[str, str], list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        customer = invoice.customer_code or invoice.customer_id or "unknown"
        month = f"{invoice.period_end.year:04d}-{invoice.period_end.month:02d}"
        row = running.setdefault((customer, month), [0, 0])
        row[0] += 1
        row[1] += invoice.subtotal.cents
    found = [
        CustomerMonth(customer=customer, month=month, bills=counts[0], charged=Money(counts[1]))
        for (customer, month), counts in running.items()
    ]
    return sorted(found, key=lambda row: (row.customer, -row.charged.cents, row.month))


def customers(tx: Transaction) -> list[str]:
    """The customers with a live bill, in code order, with no repeats."""
    seen: list[str] = []
    for row in by_customer(tx):
        if row.customer not in seen:
            seen.append(row.customer)
    return seen
