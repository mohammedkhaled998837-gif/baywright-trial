"""
Customers nobody can write to.

A customer with no email is a bill that can only be posted, a statement that can only be
handed over, and a reminder that has to be a phone call. It is not a mistake on its own,
because plenty of customers prefer the phone, but it is the first thing to look at when nobody
answers, and it is invisible in a customer list read by name.

Only live customers are listed. A supplier with no email is somebody to call, not somebody to
bill.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole
from baywright.store.catalog_checks import PartnerName as NoEmail
from baywright.store.catalog_checks import active_partners


def customers(tx: Transaction) -> list[NoEmail]:
    """Every live customer with no email address, by code."""
    return active_partners(tx, PartnerRole.CUSTOMER, lambda partner: not partner.email)
