"""How many partners the warehouse has in each role.

A partner page lists the partners; it does not say what the book is made of. A warehouse with forty
customers and one supplier is a warehouse that stops when that supplier does, and one with forty
suppliers and one customer is a warehouse with one buyer's problems. The roles are on every partner
record, and a partner can hold more than one.

Every partner counts once for each role it holds, because a partner that is both a supplier and a
customer is work in both directions. A partner that has been switched off is still counted: it is a
record somebody may need to bring back.
"""

from __future__ import annotations

from dataclasses import dataclass

from baywright.db.connection import Transaction
from baywright.store import partners
from baywright.store.report_shares import share_of

_share_of = share_of


@dataclass(frozen=True, slots=True)
class RoleCount:
    """One role: how many partners hold it and what part of the partner records that is."""

    role: str
    partners: int


def by_role(tx: Transaction) -> list[tuple[RoleCount, int]]:
    """Each role with its part of the partner records, the fullest first."""
    running: dict[str, int] = {}
    for partner in partners.list_partners(tx):
        for role in partner.roles:
            running[role.value] = running.get(role.value, 0) + 1
    whole = sum(running.values())
    found = [RoleCount(role=role, partners=count) for role, count in running.items()]
    ranked = sorted(found, key=lambda row: (-row.partners, row.role))
    return [(row, _share_of(row.partners, whole)) for row in ranked]
