"""Items nobody weighed.

Weight is what a carrier charges by, so an item with none is a shipment whose price is a guess: the
consignment note totals whatever the lines happen to weigh, which is nothing for this item, and the
carrier either bills the difference later or refuses the pallet at the door.

Only active items are listed. An archived item is not shipped, so its weight no longer decides a
price.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import RecordStatus
from baywright.store import items, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class NoWeight:
    """One item nobody weighed: its SKU and what it is called."""

    sku: str
    name: str


def items_without_weight(tx: Transaction) -> list[NoWeight]:
    """Every active item with no weight recorded, by SKU."""
    support.check_page_size(MAX_ROWS)
    found = [
        NoWeight(sku=item.sku, name=item.name)
        for item in items.list_items(tx, status=RecordStatus.ACTIVE, limit=MAX_ROWS)
        if item.weight_grams is None
    ]
    return sorted(found, key=lambda row: row.sku)
