"""What each customer is worth per bill, not just in total.

A revenue list sorts customers by what they bill, which answers how big they are and not how they
are made: one customer may bill the same money in one large bill a quarter and another in forty
small ones a month, and the second carries forty times the paperwork for the same income. The bills
are on the record, so the average bill is arithmetic over what was billed and nothing else.

The average is per bill rather than per month, because the cycle is already the cadence page's
question; this one asks what a single document is worth, which is what the cost of producing one
scales with. A voided bill is left out of both halves, and a customer with no live bill is not on
the page.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CustomerYield:
    """One customer's bills and what an average one is worth."""

    customer: str
    bills: int
    charged: Money

    @property
    def per_bill(self) -> Money:
        """What one bill is worth on average."""
        if self.bills == 0:
            return Money(0)
        return Money(self.charged.cents).scaled(
            numerator=1, denominator=self.bills, rounding=Rounding.HALF_UP
        )


def by_customer(tx: Transaction) -> list[CustomerYield]:
    """Every customer with a live bill, the one worth most per bill first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        row = running.setdefault(invoice.customer_code or "", [0, 0])
        row[0] += 1
        row[1] += invoice.subtotal.cents
    found = [
        CustomerYield(customer=customer, bills=counts[0], charged=Money(counts[1]))
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.per_bill.cents, row.customer))


def book(tx: Transaction) -> Money:
    """What the whole book charges, which the bills are spread over."""
    return sum_money([row.charged for row in by_customer(tx)])
