"""
Customers given no days to pay.

Payment terms of zero days is a decision, not a blank: the bill falls due the day it is
issued. It is sometimes right, and it is often what somebody typed when they meant thirty,
because a zero is easier to enter than a number and looks like nothing at all. The
difference matters: a customer on zero days is late the next morning, and the ageing page
will chase them for a bill they thought they had a month to pay.

Every live customer whose terms are exactly zero days is listed, so the zeros can be read
once and either kept or corrected.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole
from baywright.store.catalog_checks import PartnerName as ZeroTerms
from baywright.store.catalog_checks import active_partners


def customers(tx: Transaction) -> list[ZeroTerms]:
    """Every live customer whose payment terms are zero days, by code."""
    return active_partners(
        tx, PartnerRole.CUSTOMER, lambda partner: partner.payment_terms_days == 0
    )
