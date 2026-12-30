"""What part of each customer's billing ended up disputed.

A dispute total says what is being argued about; it does not say with whom. A customer who disputes
every third bill is a customer whose rate nobody agreed with them, and a customer who has never
disputed one is a customer whose bills are right and whose terms are worth offering to others. The
bills carry the customer and the argument, so the share is arithmetic over rows already on the
record.

The share is of the bills issued to that customer, and a voided bill counts on neither side: it was
billed and unsaid, so it is neither a bill that was argued about nor one that was not.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class CustomerDisputes:
    """One customer: how many live bills, how many disputed, and what they held back."""

    customer: str
    issued: int
    disputed: int
    held: Money

    @property
    def share_basis_points(self) -> int:
        """The disputed bills as a part of the live bills that customer has."""
        if self.issued == 0:
            return 0
        return (
            Money(self.disputed)
            .scaled(numerator=BASIS_POINTS, denominator=self.issued, rounding=Rounding.HALF_UP)
            .cents
        )


def by_customer(tx: Transaction) -> list[CustomerDisputes]:
    """Each customer with a live bill, the one who disputes most first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        customer = invoice.customer_code or invoice.customer_id or "unknown"
        row = running.setdefault(customer, [0, 0, 0])
        row[0] += 1
        if invoice.disputed_at is not None:
            row[1] += 1
            row[2] += invoice.total.cents
    found = [
        CustomerDisputes(
            customer=customer, issued=counts[0], disputed=counts[1], held=Money(counts[2])
        )
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.share_basis_points, -row.held.cents, row.customer))
