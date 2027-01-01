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

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import bill_totals
from baywright.store.report_shares import share_of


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
        return share_of(self.disputed, self.issued)


def by_customer(tx: Transaction) -> list[CustomerDisputes]:
    """Each customer with a live bill, the one who disputes most first."""
    totals = bill_totals.disputes(tx, bill_totals.customer)
    found = [
        CustomerDisputes(code, row.issued, row.affected, Money(row.cents))
        for code, row in totals.items()
    ]
    return sorted(found, key=lambda row: (-row.share_basis_points, -row.held.cents, row.customer))
