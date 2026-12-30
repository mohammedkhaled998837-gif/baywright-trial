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

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole, RecordStatus
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ZeroTerms:
    """One customer given no days to pay: its code and what it is called."""

    code: str
    name: str


def customers(tx: Transaction) -> list[ZeroTerms]:
    """Every live customer whose payment terms are zero days, by code."""
    support.check_page_size(MAX_ROWS)
    found = [
        ZeroTerms(code=partner.code, name=partner.name)
        for partner in partners.list_partners(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if partner.has_role(PartnerRole.CUSTOMER) and partner.payment_terms_days == 0
    ]
    return sorted(found, key=lambda row: row.code)
