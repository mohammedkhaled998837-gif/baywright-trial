"""The customers nobody assessed: no limit, no terms, no late-fee policy.

Every control in the money reports depends on a number somebody agreed and recorded: the
limit that stops an order, the terms that decide when a bill is late, the policy that decides
what a late bill costs. A customer without them is not a customer with a zero - they are a
customer the reports cannot judge, and the pages quietly leave them out.

So this lists the gaps rather than the values: who has no limit, who has no terms, and who has
no late-fee policy, so somebody can go and agree them. It reads the partner record and nothing
else, because a gap is a fact about the record, not about the money.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole
from baywright.store import partners

MAX_PARTNERS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CustomerGaps:
    """One customer and the settings nobody has recorded for them."""

    customer: str
    name: str
    missing: list[str]

    @property
    def complete(self) -> bool:
        """Whether every setting this page looks for is recorded."""
        return not self.missing


def report(tx: Transaction) -> list[CustomerGaps]:
    """Every customer with at least one setting missing, the emptiest first."""
    found: list[CustomerGaps] = []
    for partner in partners.list_partners(tx, role=PartnerRole.CUSTOMER, limit=MAX_PARTNERS):
        missing: list[str] = []
        if partner.credit_limit is None:
            missing.append("limit")
        if partner.payment_terms_days is None:
            missing.append("terms")
        if partner.late_fee_basis_points is None:
            missing.append("late-fee policy")
        if not missing:
            continue
        found.append(CustomerGaps(customer=partner.code, name=partner.name, missing=missing))
    return sorted(found, key=lambda row: (-len(row.missing), row.customer))
