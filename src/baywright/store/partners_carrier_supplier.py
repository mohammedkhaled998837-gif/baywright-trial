"""
Partners that are both a carrier and a supplier.

A partner that brings goods and also carries them is one company on two accounts: freight
paid to them is invoiced against one code and stock received from them against another, so
the two never meet, and a claim for a damaged delivery is argued with a record that does not
show both sides. It is common with distributors, which is why the list is for reading.

Every live partner with both the carrier and the supplier role is listed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole, RecordStatus
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CarrierSupplier:
    """One partner that both brings stock and carries it: its code and what it is called."""

    code: str
    name: str


def carrier_suppliers(tx: Transaction) -> list[CarrierSupplier]:
    """Every live partner that is both a carrier and a supplier, by code."""
    support.check_page_size(MAX_ROWS)
    found = [
        CarrierSupplier(code=partner.code, name=partner.name)
        for partner in partners.list_partners(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if partner.has_role(PartnerRole.CARRIER) and partner.has_role(PartnerRole.SUPPLIER)
    ]
    return sorted(found, key=lambda row: row.code)
