"""
Every transfer between two locations.

A transfer is stock that moved inside the building, and the reasons are the ones that matter
later: a wave was reorganised, a shelf was re-slotted, a pallet was moved out of the way.
Nothing lists them, so the question "why is this stock here" gets answered by reading two
locations' ledgers side by side.

Every transfer leg is paired with the one that completes it, so each row is one movement
from a place to a place rather than two unrelated ledger lines.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, locations, support

MAX_ROWS: Final[int] = 500
REFERENCE: Final[str] = "transfer"


@dataclass(frozen=True, slots=True)
class TransferEntry:
    """One transfer: when, which item, how much, from where and to where."""

    at: str
    sku: str
    quantity: Quantity
    source: str
    target: str
    note: str


def entries(tx: Transaction) -> list[TransferEntry]:
    """Every transfer, newest first, one row per movement."""
    support.check_page_size(MAX_ROWS)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    places = {place.id: place.code for place in locations.list_locations(tx, limit=MAX_ROWS)}
    statement = (
        "SELECT occurred_at, item_id, quantity_milli, location_id, reference_id, "
        "COALESCE(note, '') AS note FROM stock_move "
        "WHERE reference_type = ? ORDER BY occurred_at DESC, id DESC"
    )
    found: list[TransferEntry] = []
    for row in tx.query_all(statement, (REFERENCE,)):
        moved = int(row["quantity_milli"])
        # Both legs carry the pair as source|target, so a transfer reads from - to
        # whichever way the ledger wrote it.
        left, _, right = str(row["reference_id"]).partition("|")
        found.append(
            TransferEntry(
                at=str(row["occurred_at"]),
                sku=skus.get(str(row["item_id"]), str(row["item_id"])),
                quantity=Quantity(abs(moved)),
                source=places.get(left, left),
                target=places.get(right, right),
                note=str(row["note"]),
            )
        )
    return found
