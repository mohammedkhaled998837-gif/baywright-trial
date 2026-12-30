"""
Partners whose email cannot be sent to.

An address is only useful if mail can leave for it. One with no at sign, two at signs, a
space in the middle or nothing after the at sign is a bill that bounces hours later, a
reminder that never arrives, and a reply nobody sees, and none of that is visible on a
partner list that shows the field as filled.

Every live partner whose address does not look like one is listed, with the address as
stored, so it can be corrected rather than discovered at the worst moment.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class BadAddress:
    """One partner whose address cannot be sent to: its code, name and the address stored."""

    code: str
    name: str
    address: str


def _looks_sendable(address: str) -> bool:
    """Whether an address has one at sign, something on each side and no spaces."""
    if " " in address or address.count("@") != 1:
        return False
    local, _, domain = address.partition("@")
    return bool(local) and "." in domain and not domain.startswith(".") and not domain.endswith(".")


def bad_addresses(tx: Transaction) -> list[BadAddress]:
    """Every live partner with an address that cannot be sent to, by code."""
    support.check_page_size(MAX_ROWS)
    found = [
        BadAddress(code=partner.code, name=partner.name, address=partner.email or "")
        for partner in partners.list_partners(tx, limit=MAX_ROWS)
        if partner.email is not None and not _looks_sendable(partner.email.strip())
    ]
    return sorted(found, key=lambda row: row.code)
