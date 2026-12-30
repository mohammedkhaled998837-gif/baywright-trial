"""
How many partners can actually be rung, by the side they are on.

A number recorded on six partners out of forty is not a contact list, it is a habit that has
not started yet. Counting the coverage says whether the numbers are worth looking for before
a driver needs one, and it keeps suppliers and customers apart because they are rung about
different things: a supplier about a delivery, a customer about a bill.

Only live partners count. A partner on hold or closed is not somebody the gate will ring
today, and including them would make the coverage look worse than the work in front of
anybody.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole, RecordStatus
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class Coverage:
    """One side of the ledger: how many partners there are and how many can be rung."""

    side: str
    partners: int
    with_number: int

    @property
    def without(self) -> int:
        """How many partners on this side cannot be rung."""
        return self.partners - self.with_number

    @property
    def share(self) -> float:
        """What fraction of this side can be rung."""
        return self.with_number / self.partners if self.partners else 0.0


@dataclass(frozen=True, slots=True)
class CoverageReport:
    """Both sides of the ledger, suppliers first."""

    sides: list[Coverage]

    @property
    def partners(self) -> int:
        """How many live partners were counted."""
        return sum(side.partners for side in self.sides)

    @property
    def with_number(self) -> int:
        """How many of them can be rung."""
        return sum(side.with_number for side in self.sides)


def report(tx: Transaction) -> CoverageReport:
    """Count the live partners on each side and how many carry a number."""
    support.check_page_size(MAX_ROWS)
    counted = {"supplier": [0, 0], "customer": [0, 0]}
    for partner in partners.list_partners(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS):
        for role, side in ((PartnerRole.SUPPLIER, "supplier"), (PartnerRole.CUSTOMER, "customer")):
            if not partner.has_role(role):
                continue
            counted[side][0] += 1
            if partner.phone:
                counted[side][1] += 1
    return CoverageReport(
        sides=[
            Coverage(side=side, partners=counts[0], with_number=counts[1])
            for side, counts in counted.items()
        ]
    )
