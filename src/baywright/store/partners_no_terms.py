"""
Customers nobody agreed payment terms with.

Payment terms are the only thing that decides when a bill is late. A customer with none is a
bill that is neither due nor overdue: the ageing page has no date to put it against, the late-
fee rule has no day to start from, and the customer is chased whenever somebody remembers
rather than on an agreed day.

Only customers are listed. A supplier with no terms is a supplier paid on invoice, which is a
decision somebody made; a customer with no terms is a date nobody set.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole
from baywright.store.catalog_checks import PartnerName as NoTerms
from baywright.store.catalog_checks import active_partners


def customers(tx: Transaction) -> list[NoTerms]:
    """Every live customer with no payment terms, by code."""
    return active_partners(
        tx, PartnerRole.CUSTOMER, lambda partner: partner.payment_terms_days is None
    )
