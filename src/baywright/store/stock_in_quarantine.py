"""
Stock held in quarantine.

Quarantine is where stock goes when nobody trusts it yet: a delivery that arrived damaged, a
batch the supplier is querying, units a count could not explain. The point of the place is
that the stock leaves it, one way or the other. Stock that stays there is money frozen in a
corner of the building, absent from every pick, and it is counted as held in every total
without anybody saying why.

Every item with units in a quarantine location is listed, the one holding most first.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.spec.enums import LocationKind
from baywright.store.stock_totals import ItemStock as QuarantinedStock
from baywright.store.stock_totals import by_location_kind


def stock_held(tx: Transaction) -> list[QuarantinedStock]:
    """Every item with units in quarantine, the most units first."""
    return by_location_kind(tx, LocationKind.QUARANTINE)
