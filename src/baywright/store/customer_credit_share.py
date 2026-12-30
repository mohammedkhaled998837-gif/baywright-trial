"""What part of each customer's billing was given back to them in credit notes.

A credit total says what the warehouse gave back; it does not say to whom. A customer who was billed
a thousand and credited three hundred is a customer whose rate is wrong, and one who was billed the
same thousand and credited nothing is a customer whose rate is right; the two are identical in a
billing total and in a credit total taken on its own. The bills carry the customer and the money,
and the credit notes carry the bill they came off, so the share is arithmetic over rows already
on the record.

The share is of the subtotal billed, before tax, because tax is the tax authority's money and is not
the warehouse's to give back. A voided bill is left out of both sides: it was billed and unsaid, so
neither its money nor the credits against it belong to the relationship.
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
class CustomerCredits:
    """One customer: what they were billed, what was given back, and the part that was."""

    customer: str
    billed: Money
    credited: Money

    @property
    def share_basis_points(self) -> int:
        """The credited money as a part of the billed money."""
        if self.billed.cents == 0:
            return 0
        return (
            Money(self.credited.cents)
            .scaled(
                numerator=BASIS_POINTS, denominator=self.billed.cents, rounding=Rounding.HALF_UP
            )
            .cents
        )


def by_customer(tx: Transaction) -> list[CustomerCredits]:
    """Each customer with a live bill, the one whose billing was given back most first."""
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
    found = [
        CustomerCredits(
            customer=customer,
            billed=Money(cents),
            credited=Money(credited.get(customer, 0)),
        )
        for customer, cents in billed.items()
    ]
    return sorted(
        found, key=lambda row: (-row.share_basis_points, -row.credited.cents, row.customer)
    )
