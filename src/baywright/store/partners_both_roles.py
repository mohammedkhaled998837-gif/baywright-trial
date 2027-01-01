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

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole
from baywright.store.catalog_checks import PartnerName as BothRoles
from baywright.store.catalog_checks import active_partners


def partners_on_both_sides(tx: Transaction) -> list[BothRoles]:
    """Every live partner that is both a supplier and a customer, by code."""
    return active_partners(
        tx, PartnerRole.SUPPLIER, lambda partner: partner.has_role(PartnerRole.CUSTOMER)
    )
