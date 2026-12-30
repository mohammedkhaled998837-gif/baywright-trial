"""When each customer was first billed, and what they have been worth since.

A revenue page sums the book; it does not say whether the book is growing from new customers or
from the same ones spending more. The first bill on the record dates a relationship, and everything
billed since is what the relationship has been worth, so a customer taken on last month and one
here since the first bill are told apart by a date that is already stored.

The month is the month the first bill's period ended in, which is when the work started. A customer
whose first bill is recent is new business; a customer whose first bill is old and whose last is
old too is one the warehouse may already have lost, so the last bill is carried as well.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CustomerFirst:
    """One customer's first and last bill, and what they have been billed in between."""

    customer: str
    first_billed: date
    last_billed: date
    bills: int
    billed: Money


def by_customer(tx: Transaction) -> list[CustomerFirst]:
    """Every customer with a live bill, the newest relationship first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        row = running.setdefault(invoice.customer_code or "", [0, 0, 0, 0])
        start = invoice.period_end.toordinal()
        row[0] = min(row[0], start) if row[0] else start
        row[1] = max(row[1], start)
        row[2] += 1
        row[3] += invoice.subtotal.cents
    found = [
        CustomerFirst(
            customer=customer,
            first_billed=date.fromordinal(counts[0]),
            last_billed=date.fromordinal(counts[1]),
            bills=counts[2],
            billed=Money(counts[3]),
        )
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (row.first_billed, row.customer), reverse=True)


def book(tx: Transaction) -> Money:
    """What every customer has been billed, added up."""
    return sum_money([row.billed for row in by_customer(tx)])
