"""
Suppliers nobody has received from.

A supplier record with no receipt against it is either a company that was assessed and never
used, or a duplicate of one that is used under another code. Both matter: the first is a
relationship somebody thinks exists, and the second is the reason the price on a purchase
cannot be compared with itself.

Only live partners with the supplier role are listed, and only those no receipt names.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole
from baywright.store.catalog_checks import PartnerName as NeverUsed
from baywright.store.catalog_checks import active_partners


def suppliers_without_receipts(tx: Transaction) -> list[NeverUsed]:
    """Every live supplier no receipt names, by code."""
    used = {
        str(row["supplier_id"]) for row in tx.query_all("SELECT DISTINCT supplier_id FROM receipt")
    }
    return active_partners(tx, PartnerRole.SUPPLIER, lambda partner: partner.id not in used)
