"""Active records matching a catalog check, in the order used at the desk."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole, RecordStatus
from baywright.store import items, partners


@dataclass(frozen=True, slots=True)
class ItemName:
    sku: str
    name: str


def active_items(tx: Transaction, matches: Callable[[items.Item], bool]) -> list[ItemName]:
    found = [
        ItemName(item.sku, item.name)
        for item in items.list_items(tx, status=RecordStatus.ACTIVE)
        if matches(item)
    ]
    return sorted(found, key=lambda row: row.sku)


@dataclass(frozen=True, slots=True)
class PartnerName:
    code: str
    name: str


def active_partners(
    tx: Transaction, role: PartnerRole, matches: Callable[[partners.Partner], bool]
) -> list[PartnerName]:
    found = [
        PartnerName(partner.code, partner.name)
        for partner in partners.list_partners(tx, status=RecordStatus.ACTIVE)
        if partner.has_role(role) and matches(partner)
    ]
    return sorted(found, key=lambda row: row.code)
