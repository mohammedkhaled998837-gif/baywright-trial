"""
Items that never arrived.

An active item with no lot against it has never been received, which means the catalogue
promises stock nobody has ever held: an order for it opens, allocation finds nothing, and
the shortage it creates is blamed on the supplier who was never asked. It is what a
catalogue entry looks like when it was created for a listing, an import or a price enquiry
and then forgotten.

Every active item that no lot names is listed, by SKU.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import RecordStatus
from baywright.store import items, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class NeverReceived:
    """One item nothing has arrived for: its SKU and what it is called."""

    sku: str
    name: str


def items_never_received(tx: Transaction) -> list[NeverReceived]:
    """Every active item that no lot names, by SKU."""
    support.check_page_size(MAX_ROWS)
    received = {str(row["item_id"]) for row in tx.query_all("SELECT DISTINCT item_id FROM lot")}
    found = [
        NeverReceived(sku=item.sku, name=item.name)
        for item in items.list_items(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if item.id not in received
    ]
    return sorted(found, key=lambda row: row.sku)
