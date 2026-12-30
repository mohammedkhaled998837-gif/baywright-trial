"""What part of the money received came from each customer.

A collections page says what each customer has paid; it does not say what part of the month's cash
one customer is. A book where a third of the money comes from one customer is a book that depends on
that customer, and the dependency is invisible in a list of payments that are all in order. The
payments carry the bill they were paid against and the bill carries the customer, so the share is
arithmetic over rows already on the record.

The share is of the money received, not of the money billed: a customer who was billed a great deal
and paid none of it is not a third of the cash, and that is the honest reading of a cash
conversation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import invoicing, payments

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class CustomerCash:
    """One customer: how many payments arrived from them and what they came to."""

    customer: str
    payments: int
    received: Money


def by_customer(tx: Transaction) -> list[tuple[CustomerCash, int]]:
    """Each customer with a payment, the one who brought most money first."""
    owners = {
        invoice.id: invoice.customer_code or invoice.customer_id or "unknown"
        for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
    }
    running: dict[str, list[int]] = {}
    for payment in payments.payments(tx, limit=MAX_ROWS):
        if payment.invoice_id not in owners:
            continue
        customer = owners[payment.invoice_id]
        row = running.setdefault(customer, [0, 0])
        row[0] += 1
        row[1] += payment.amount.cents
    whole = sum(counts[1] for counts in running.values())
    found = [
        CustomerCash(customer=customer, payments=counts[0], received=Money(counts[1]))
        for customer, counts in running.items()
    ]
    ranked = sorted(found, key=lambda row: (-row.received.cents, row.customer))
    return [(row, _share_of(row.received.cents, whole)) for row in ranked]


def _share_of(part: int, whole: int) -> int:
    """A part of a whole in basis points, rounded the way money is rounded here."""
    if whole == 0:
        return 0
    return (
        Money(part)
        .scaled(numerator=BASIS_POINTS, denominator=whole, rounding=Rounding.HALF_UP)
        .cents
    )
