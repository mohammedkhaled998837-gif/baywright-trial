"""What part of each customer's bills was voided, and what money that took off the book.

A void rate says how often the warehouse unsays a bill; it does not say to whom. A book that voids
one bill in fifty looks healthy until the fifty belong to one customer whose account is being set up
wrongly every month, and a customer whose bills are never voided is a customer whose setup is right
and worth copying. The bills carry the customer and the void, so the share is arithmetic over rows
already on the record.

The share is of the bills issued to that customer, because a void is a mistake made per bill. A
customer with no bill at all is not listed: there is nothing to be a part of.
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
class CustomerVoids:
    """One customer: how many bills, how many voided, and what the voided ones carried."""

    customer: str
    issued: int
    voided: int
    lost: Money

    @property
    def share_basis_points(self) -> int:
        """The voided bills as a part of the ones issued to that customer."""
        if self.issued == 0:
            return 0
        return (
            Money(self.voided)
            .scaled(numerator=BASIS_POINTS, denominator=self.issued, rounding=Rounding.HALF_UP)
            .cents
        )


def by_customer(tx: Transaction) -> list[CustomerVoids]:
    """Each customer with a bill, the one whose bills were voided most first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        customer = invoice.customer_code or invoice.customer_id or "unknown"
        row = running.setdefault(customer, [0, 0, 0])
        row[0] += 1
        if invoice.voided_at is not None:
            row[1] += 1
            row[2] += invoice.total.cents
    found = [
        CustomerVoids(customer=customer, issued=counts[0], voided=counts[1], lost=Money(counts[2]))
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.share_basis_points, -row.lost.cents, row.customer))
