"""What each customer was billed net of what was given back, and what part of the book that is.

A billing total counts what went out and a credit total counts what came back, and neither answers
the question the owner asks, which is what the customer is actually worth. A customer billed a
thousand and credited three hundred is a three-hundred-pound-a-month customer with a rate problem,
and a book whose billing is growing while its net is flat is a book buying revenue with credits. The
bills and the credit notes are both on the record, so the net is arithmetic over them.

The net is the subtotal billed less the credits written against it, before tax: tax is the tax
authority's money and never the warehouse's. A voided bill is left out of both sides, because it was
billed and unsaid.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import credit_notes, invoicing

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class CustomerNet:
    """One customer: what they were billed, what was given back, and what is left."""

    customer: str
    billed: Money
    credited: Money

    @property
    def net(self) -> Money:
        """What the customer is worth once the credits are taken off."""
        return Money(self.billed.cents - self.credited.cents)


def by_customer(tx: Transaction) -> list[tuple[CustomerNet, int]]:
    """Each customer with a live bill, the one worth most net first, with its part of the book."""
    owners: dict[str, str] = {}
    billed: dict[str, int] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        customer = invoice.customer_code or invoice.customer_id or "unknown"
        owners[invoice.id] = customer
        billed[customer] = billed.get(customer, 0) + invoice.subtotal.cents
    credited: dict[str, int] = {}
    for credit in credit_notes.credit_notes(tx, limit=MAX_ROWS):
        if credit.invoice_id not in owners:
            continue
        customer = owners[credit.invoice_id]
        credited[customer] = credited.get(customer, 0) + credit.amount.cents
    whole = sum(billed.get(customer, 0) - credited.get(customer, 0) for customer in billed)
    found = [
        CustomerNet(
            customer=customer,
            billed=Money(cents),
            credited=Money(credited.get(customer, 0)),
        )
        for customer, cents in billed.items()
    ]
    ranked = sorted(found, key=lambda row: (-row.net.cents, row.customer))
    return [(row, _share_of(row.net.cents, whole)) for row in ranked]


def _share_of(part: int, whole: int) -> int:
    """A part of a whole in basis points, rounded the way money is rounded here."""
    if whole == 0:
        return 0
    return (
        Money(part)
        .scaled(numerator=BASIS_POINTS, denominator=whole, rounding=Rounding.HALF_UP)
        .cents
    )
