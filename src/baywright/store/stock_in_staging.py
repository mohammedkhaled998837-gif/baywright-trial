"""Stock that is sitting in staging.

Staging is a place stock passes through: it goes in when an order is picked and out when the order
ships. Stock that stays there is neither on the shelf nor gone, so it is missing from every pick, it
occupies the space the next wave needs, and a count of the shelves cannot find it. It happens when a
picked order is cancelled, when a shipment is refused, and when a putaway was aimed at staging.

Every item with units in a staging location is listed, the one holding most first.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.spec.enums import LocationKind
from baywright.store.stock_totals import ItemStock as StagedStock
from baywright.store.stock_totals import by_location_kind


def stock_waiting(tx: Transaction) -> list[StagedStock]:
    """Every item with units in staging, the most units first."""
    return by_location_kind(tx, LocationKind.STAGING)
