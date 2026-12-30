"""
Customers on payment terms nobody works in.

Terms are agreed in a handful of shapes: on receipt, a week, a fortnight, a month, forty-
five days, two months, ninety. A customer on eleven days or thirty-seven is a number
somebody typed rather than a term somebody agreed, and it lands the bill on a day no chase
list looks at, because the ageing buckets are built on the shapes everybody uses.

Every live customer whose terms fall outside the usual set is listed with the days they
carry.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole, RecordStatus
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500
USUAL_TERMS: Final[frozenset[int]] = frozenset({0, 7, 14, 30, 45, 60, 90})


@dataclass(frozen=True, slots=True)
class OddTerms:
    """One customer on unusual terms: its code, name and the days agreed."""

    code: str
    name: str
    days: int


def customers_on_odd_terms(tx: Transaction) -> list[OddTerms]:
    """Every live customer whose terms are outside the usual set, by code."""
    support.check_page_size(MAX_ROWS)
    found = [
        OddTerms(code=partner.code, name=partner.name, days=partner.payment_terms_days)
        for partner in partners.list_partners(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if partner.has_role(PartnerRole.CUSTOMER)
        and partner.payment_terms_days is not None
        and partner.payment_terms_days not in USUAL_TERMS
    ]
    return sorted(found, key=lambda row: (row.days, row.code))
