"""Items nobody weighed.

Weight is what a carrier charges by, so an item with none is a shipment whose price is a guess: the
consignment note totals whatever the lines happen to weigh, which is nothing for this item, and the
carrier either bills the difference later or refuses the pallet at the door.

Only active items are listed. An archived item is not shipped, so its weight no longer decides a
price.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.store.catalog_checks import ItemName as NoWeight
from baywright.store.catalog_checks import active_items


def items_without_weight(tx: Transaction) -> list[NoWeight]:
    """Every active item with no weight recorded, by SKU."""
    return active_items(tx, lambda item: item.weight_grams is None)
