"""
Suppliers nobody has received from.

A supplier record with no receipt against it is either a company that was assessed and never
used, or a duplicate of one that is used under another code. Both matter: the first is a
relationship somebody thinks exists, and the second is the reason the price on a purchase
cannot be compared with itself.

Only live partners with the supplier role are listed, and only those no receipt names.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole, RecordStatus
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class NeverUsed:
    """One supplier no receipt names: its code and what it is called."""

    code: str
    name: str


def suppliers_without_receipts(tx: Transaction) -> list[NeverUsed]:
    """Every live supplier no receipt names, by code."""
    support.check_page_size(MAX_ROWS)
    used = {
        str(row["supplier_id"]) for row in tx.query_all("SELECT DISTINCT supplier_id FROM receipt")
    }
    found = [
        NeverUsed(code=partner.code, name=partner.name)
        for partner in partners.list_partners(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if partner.has_role(PartnerRole.SUPPLIER) and partner.id not in used
    ]
    return sorted(found, key=lambda row: row.code)
