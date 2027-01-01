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

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import bill_totals
from baywright.store.report_shares import share_of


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
        return share_of(self.voided, self.issued)


def by_customer(tx: Transaction) -> list[CustomerVoids]:
    """Each customer with a bill, the one whose bills were voided most first."""
    totals = bill_totals.voids(tx, bill_totals.customer)
    found = [
        CustomerVoids(code, row.issued, row.affected, Money(row.cents))
        for code, row in totals.items()
    ]
    return sorted(found, key=lambda row: (-row.share_basis_points, -row.lost.cents, row.customer))
