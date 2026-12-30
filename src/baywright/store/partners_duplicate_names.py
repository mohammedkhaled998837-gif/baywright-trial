"""
Partners that share a name.

Two partner records with one name is one company counted twice: their bills sit on two
accounts, the credit limit applies to half of what they owe, the ageing page shows two small
balances instead of one large one, and whoever chases the money has to know which of the two
to write to. It is how a second record gets created when nobody finds the first.

Names are compared after trimming, collapsing spaces and folding case, because "Cafe Nile" and
"cafe nile" are the same customer to everyone except the database.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import partners, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SharedPartnerName:
    """One name held by more than one partner: the name and the codes that share it."""

    name: str
    codes: tuple[str, ...]


def _fold(name: str) -> str:
    """The form two names are compared in: trimmed, spaces collapsed, case folded."""
    return " ".join(name.split()).casefold()


def names(tx: Transaction) -> list[SharedPartnerName]:
    """Every name shared by two or more live partners, by name."""
    support.check_page_size(MAX_ROWS)
    grouped: dict[str, list[str]] = defaultdict(list)
    labels: dict[str, str] = {}
    for partner in partners.list_partners(tx, limit=MAX_ROWS):
        key = _fold(partner.name)
        grouped[key].append(partner.code)
        labels.setdefault(key, " ".join(partner.name.split()))
    found = [
        SharedPartnerName(name=labels[key], codes=tuple(sorted(codes)))
        for key, codes in grouped.items()
        if len(codes) > 1
    ]
    return sorted(found, key=lambda row: row.name.casefold())
