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

from baywright.db.connection import Transaction
from baywright.store.catalog_checks import ItemName as NeverReceived
from baywright.store.catalog_checks import active_items


def items_never_received(tx: Transaction) -> list[NeverReceived]:
    """Every active item that no lot names, by SKU."""
    received = {str(row["item_id"]) for row in tx.query_all("SELECT DISTINCT item_id FROM lot")}
    return active_items(tx, lambda item: item.id not in received)
