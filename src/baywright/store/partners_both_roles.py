"""
Partners that are both a supplier and a customer.

One record on both sides of the book is a set-off nobody recorded: money owed to them and
money owed by them sit on two balances that are never netted, the credit limit that caps what
they may owe also hangs over what they are owed, and a payment arriving from them can be
posted against the wrong side. It is often right for a company to be both, which is why the
list is worth reading rather than changing: what matters is that somebody knows the two
balances belong to one company.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole, RecordStatus
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class BothRoles:
    """One partner on both sides of the book: its code and what it is called."""

    code: str
    name: str


def partners_on_both_sides(tx: Transaction) -> list[BothRoles]:
    """Every live partner that is both a supplier and a customer, by code."""
    support.check_page_size(MAX_ROWS)
    found = [
        BothRoles(code=partner.code, name=partner.name)
        for partner in partners.list_partners(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if partner.has_role(PartnerRole.SUPPLIER) and partner.has_role(PartnerRole.CUSTOMER)
    ]
    return sorted(found, key=lambda row: row.code)
