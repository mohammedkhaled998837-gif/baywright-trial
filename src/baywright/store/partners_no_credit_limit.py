"""Customers nobody capped.

A credit limit is the only place the book says how much a customer may owe before somebody looks at
the account again. A customer with no limit has no ceiling at all: every order passes the exposure
check, the credit page cannot say how close they are to anything, and the first sign of trouble is a
bill nobody wanted to have written.

Only live customers are listed. A supplier with no limit is not a customer and has nothing to cap.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole
from baywright.store.catalog_checks import PartnerName as NoLimit
from baywright.store.catalog_checks import active_partners


def customers(tx: Transaction) -> list[NoLimit]:
    """Every live customer with no credit limit, by code."""
    return active_partners(tx, PartnerRole.CUSTOMER, lambda partner: partner.credit_limit is None)
