"""The codes a listing prints in place of an identifier.

A stock row stores a location id and a lot id, but an operator reads a code. The
two maps are built the same way everywhere they are needed, so they are built
here once instead of in each command that prints a row.
"""

from __future__ import annotations

from baywright.db.connection import Transaction
from baywright.store import locations as location_store
from baywright.store import lots as lot_store


def label_maps(tx: Transaction) -> tuple[dict[str, str], dict[str, str]]:
    """Location codes and lot codes, each keyed by the identifier a row carries."""
    codes = {place.id: place.code for place in location_store.list_locations(tx)}
    lots = {entry.id: entry.code for entry in lot_store.list_lots(tx)}
    return codes, lots
