"""
Every write-off, with the reason somebody gave.

A write-off is a decision, and the reason on it is the only thing that says whether the
stock was damaged, expired, sampled or stolen. The ledger keeps them, but nothing lists
them: the movement pages are per item and per location, and the audit trail is per action,
so a month of write-offs has to be assembled by hand.

Every write-off is listed newest first with the item, the place, the units and the reason.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, locations, support

MAX_ROWS: Final[int] = 500
REFERENCE: Final[str] = "write-off"


@dataclass(frozen=True, slots=True)
class WriteOffEntry:
    """One write-off: when, which item, how much, where and why."""

    at: str
    sku: str
    quantity: Quantity
    place: str
    reason: str


def entries(tx: Transaction) -> list[WriteOffEntry]:
    """Every write-off, newest first."""
    support.check_page_size(MAX_ROWS)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    places = {place.id: place.code for place in locations.list_locations(tx, limit=MAX_ROWS)}
    statement = (
        "SELECT occurred_at, item_id, quantity_milli, location_id, COALESCE(note, '') AS note "
        "FROM stock_move WHERE reference_type = ? ORDER BY occurred_at DESC, id DESC"
    )
    return [
        WriteOffEntry(
            at=str(row["occurred_at"]),
            sku=skus.get(str(row["item_id"]), str(row["item_id"])),
            quantity=Quantity(-int(row["quantity_milli"])),
            place=places.get(str(row["location_id"]), str(row["location_id"] or "")),
            reason=str(row["note"]),
        )
        for row in tx.query_all(statement, (REFERENCE,))
    ]
