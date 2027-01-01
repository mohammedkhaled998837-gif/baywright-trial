"""
Customers allowed to owe nothing.

A credit limit of zero is not the same as no limit: it is a wall. Every order for that
customer fails the exposure check, so they cannot buy anything at all, and the refusal reads
like a limit being reached rather than a number somebody typed. It is the shape a mistaken
entry takes, and it is invisible on a credit page that lists limits, because zero is a value
there.

Every live customer whose limit is exactly zero is listed, so the walls can be read once and
either lifted or written down as deliberate.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole
from baywright.store.catalog_checks import PartnerName as ZeroLimit
from baywright.store.catalog_checks import active_partners


def customers(tx: Transaction) -> list[ZeroLimit]:
    """Every live customer whose credit limit is zero, by code."""
    return active_partners(
        tx,
        PartnerRole.CUSTOMER,
        lambda partner: partner.credit_limit is not None and partner.credit_limit.cents == 0,
    )
