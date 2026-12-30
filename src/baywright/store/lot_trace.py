"""
Every movement of one lot, and the document behind it.

A lot's history is the answer to two questions that arrive together: where did this pallet
go, and what took it there. The item ledger answers the first for an item as a whole and
says nothing about which pallet; the movement table has both, but nothing reads it for one
lot.

Every move of one lot is listed newest first with the document that caused it, so a recall
can follow a pallet from the door to the customer without reading the whole ledger.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import lots, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class LotMove:
    """One move of one lot: when, what kind, how much and which document caused it."""

    at: str
    kind: str
    quantity: Quantity
    reference: str


def trace(tx: Transaction, *, reference: str) -> list[LotMove]:
    """Every move of one lot, newest first."""
    support.check_page_size(MAX_ROWS)
    lot = lots.resolve(tx, reference)
    statement = (
        "SELECT occurred_at, kind, quantity_milli, reference_type, reference_id "
        "FROM stock_move WHERE lot_id = ? ORDER BY occurred_at DESC, id DESC"
    )
    return [
        LotMove(
            at=str(row["occurred_at"]),
            kind=str(row["kind"]),
            quantity=Quantity(int(row["quantity_milli"])),
            reference=f"{row['reference_type']}:{row['reference_id']}",
        )
        for row in tx.query_all(statement, (lot.id,))
    ]
