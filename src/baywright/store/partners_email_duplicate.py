"""
Partners that share one email address.

One address on two partner records is one inbox answering for two accounts: a bill sent to it
cannot be traced to the right account, a reply arrives from a person who may be answering for
either, and two records that look separate to the book are one company to everybody outside
it. It is also the quickest signal that a duplicate record exists, because an address is
harder to mistype than a name.

Addresses are compared trimmed and folded to lower case, because mail does not care which way
they were typed.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SharedAddress:
    """One address held by more than one partner: the address and the codes that share it."""

    address: str
    codes: tuple[str, ...]


def shared_addresses(tx: Transaction) -> list[SharedAddress]:
    """Every address two or more live partners answer at, by address."""
    support.check_page_size(MAX_ROWS)
    grouped: dict[str, list[str]] = defaultdict(list)
    for partner in partners.list_partners(tx, limit=MAX_ROWS):
        address = (partner.email or "").strip().casefold()
        if address:
            grouped[address].append(partner.code)
    found = [
        SharedAddress(address=address, codes=tuple(sorted(codes)))
        for address, codes in grouped.items()
        if len(codes) > 1
    ]
    return sorted(found, key=lambda row: row.address)
