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

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole, RecordStatus
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class NoTerms:
    """One customer with no payment terms: who they are and what they are called."""

    code: str
    name: str


def customers(tx: Transaction) -> list[NoTerms]:
    """Every live customer with no payment terms, by code."""
    support.check_page_size(MAX_ROWS)
    found = [
        NoTerms(code=partner.code, name=partner.name)
        for partner in partners.list_partners(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if partner.has_role(PartnerRole.CUSTOMER) and partner.payment_terms_days is None
    ]
    return sorted(found, key=lambda row: row.code)
