"""Customers nobody capped.

A credit limit is the only place the book says how much a customer may owe before somebody looks at
the account again. A customer with no limit has no ceiling at all: every order passes the exposure
check, the credit page cannot say how close they are to anything, and the first sign of trouble is a
bill nobody wanted to have written.

Only live customers are listed. A supplier with no limit is not a customer and has nothing to cap.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole, RecordStatus
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class NoLimit:
    """One customer with no credit limit: who they are and what they are called."""

    code: str
    name: str


def customers(tx: Transaction) -> list[NoLimit]:
    """Every live customer with no credit limit, by code."""
    support.check_page_size(MAX_ROWS)
    found = [
        NoLimit(code=partner.code, name=partner.name)
        for partner in partners.list_partners(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if partner.has_role(PartnerRole.CUSTOMER) and partner.credit_limit is None
    ]
    return sorted(found, key=lambda row: row.code)
