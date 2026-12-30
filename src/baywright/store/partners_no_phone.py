"""
Suppliers and customers nobody can ring.

A short delivery, a driver at the wrong gate, a pallet nobody can find: all of them are
settled by a telephone call, and none of them by an email that is read tomorrow. A partner
with no number is a problem that only shows up in the middle of one, which is the worst time
to find it.

Both sides are listed. A supplier without a number is a delivery that cannot be chased, and
a customer without one is a customer who cannot be rung about the bill, so the page keeps
the two apart rather than lumping them together.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole, RecordStatus
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class NoPhone:
    """One partner with no telephone number: its code, its name and the side it is on."""

    code: str
    name: str
    side: str


def partners_without_phone(tx: Transaction) -> list[NoPhone]:
    """Every live partner with no telephone number, suppliers and customers apart."""
    support.check_page_size(MAX_ROWS)
    found: list[NoPhone] = []
    for partner in partners.list_partners(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS):
        if partner.phone:
            continue
        for role, side in ((PartnerRole.SUPPLIER, "supplier"), (PartnerRole.CUSTOMER, "customer")):
            if partner.has_role(role):
                found.append(NoPhone(code=partner.code, name=partner.name, side=side))
    return sorted(found, key=lambda row: (row.side, row.code))
