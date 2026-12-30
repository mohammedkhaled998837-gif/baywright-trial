"""How many bills each customer still has open, not only how much they owe.

An open balance is one number per customer, and a customer owing a thousand pounds on one bill is
not the same customer as one owing a thousand on nine. The second is nine documents to chase, nine
chances for a query and nine payments to match, and a collections week that plans by money alone
plans for the wrong amount of work.

The average is per open bill, so a customer with many small open bills and one with a single large
one are told apart by the size of the document rather than by the total. Bills paid down to nothing
are not open, and a voided bill was never owed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import balance, invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class OpenBills:
    """One customer's open bills and what an average one still owes."""

    customer: str
    bills: int
    open: Money

    @property
    def average(self) -> Money:
        """What one open bill still owes on average."""
        if self.bills == 0:
            return Money(0)
        return Money(self.open.cents).scaled(
            numerator=1, denominator=self.bills, rounding=Rounding.HALF_UP
        )


def by_customer(tx: Transaction) -> list[OpenBills]:
    """Every customer with an open bill, the most bills first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        owed = balance.outstanding_of(tx, invoice.id).cents
        if owed <= 0:
            continue
        row = running.setdefault(invoice.customer_code or "", [0, 0])
        row[0] += 1
        row[1] += owed
    found = [
        OpenBills(customer=customer, bills=counts[0], open=Money(counts[1]))
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.bills, -row.open.cents, row.customer))
