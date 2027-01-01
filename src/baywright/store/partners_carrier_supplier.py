"""
Partners that are both a carrier and a supplier.

A partner that brings goods and also carries them is one company on two accounts: freight
paid to them is invoiced against one code and stock received from them against another, so
the two never meet, and a claim for a damaged delivery is argued with a record that does not
show both sides. It is common with distributors, which is why the list is for reading.

Every live partner with both the carrier and the supplier role is listed.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole
from baywright.store.catalog_checks import PartnerName as CarrierSupplier
from baywright.store.catalog_checks import active_partners


def carrier_suppliers(tx: Transaction) -> list[CarrierSupplier]:
    """Every live partner that is both a carrier and a supplier, by code."""
    return active_partners(
        tx, PartnerRole.CARRIER, lambda partner: partner.has_role(PartnerRole.SUPPLIER)
    )
