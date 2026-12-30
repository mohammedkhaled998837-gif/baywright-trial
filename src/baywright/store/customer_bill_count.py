"""How many bills each customer has had, and what an average one came to.

An invoice-size page says how large a customer's bills are; it does not say how many of them there
were. A customer billed ten small bills a year costs ten times the paperwork of one billed a single
large one, and the two can carry the same money. The bills carry the customer, so the count and the
average are arithmetic over rows already on the record.

A voided bill is not counted: it was billed and unsaid, and a count that kept it would show
paperwork nobody is owed for. The money is the subtotal, before tax, because tax is the tax
authority's money and is not what the customer bought.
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
class CustomerBills:
    """One customer: how many bills they have had and what they came to."""

    customer: str
    bills: int
    charged: Money

    @property
    def average(self) -> Money:
        """What one of that customer's bills came to on average."""
        if self.bills == 0:
            return Money(0)
        return Money(self.charged.cents).scaled(
            numerator=1, denominator=self.bills, rounding=Rounding.HALF_UP
        )


def by_customer(tx: Transaction) -> list[CustomerBills]:
    """Each customer with a live bill, the one with most bills first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        customer = invoice.customer_code or invoice.customer_id or "unknown"
        row = running.setdefault(customer, [0, 0])
        row[0] += 1
        row[1] += invoice.subtotal.cents
    found = [
        CustomerBills(customer=customer, bills=counts[0], charged=Money(counts[1]))
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.bills, -row.charged.cents, row.customer))
