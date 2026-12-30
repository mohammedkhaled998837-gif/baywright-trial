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

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole, RecordStatus
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ZeroLimit:
    """One customer who may owe nothing: its code and what it is called."""

    code: str
    name: str


def customers(tx: Transaction) -> list[ZeroLimit]:
    """Every live customer whose credit limit is zero, by code."""
    support.check_page_size(MAX_ROWS)
    found = [
        ZeroLimit(code=partner.code, name=partner.name)
        for partner in partners.list_partners(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if partner.has_role(PartnerRole.CUSTOMER)
        and partner.credit_limit is not None
        and partner.credit_limit.cents == 0
    ]
    return sorted(found, key=lambda row: row.code)
