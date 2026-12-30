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

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole, RecordStatus
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class NoEmail:
    """One customer with no email address: its code and what it is called."""

    code: str
    name: str


def customers(tx: Transaction) -> list[NoEmail]:
    """Every live customer with no email address, by code."""
    support.check_page_size(MAX_ROWS)
    found = [
        NoEmail(code=partner.code, name=partner.name)
        for partner in partners.list_partners(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if partner.has_role(PartnerRole.CUSTOMER) and not partner.email
    ]
    return sorted(found, key=lambda row: row.code)
