"""
One receipt from what it says to what it actually moved.

A receipt is a claim: these lines, these quantities, from this supplier. Posting it turns
the claim into stock, and the ledger is where that happens. When the two disagree - a line
of forty units and thirty-eight units moved - the paperwork and the shelf tell different
stories and one of them is wrong.

Reading both together answers the question a shortage starts with: what did the receipt say,
what did the ledger move, and where did the difference go. Nothing here changes either side;
it only puts them side by side with the lines that produced them.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import items, partners, receiving

MAX_ROWS: Final[int] = 500

MOVES: Final[str] = (
    "SELECT occurred_at, kind, item_id, location_id, quantity_milli FROM stock_move "
    "WHERE reference_type = 'receipt' AND reference_id = ? ORDER BY occurred_at, id"
)

PUTAWAYS: Final[str] = (
    "SELECT m.occurred_at, m.kind, m.item_id, m.location_id, m.quantity_milli "
    "FROM stock_move m "
    "JOIN lot l ON l.id = m.lot_id "
    "JOIN receipt_line rl ON rl.receipt_id = ? AND rl.item_id = l.item_id AND rl.lot_code = l.code "
    "WHERE m.reference_type = 'putaway' ORDER BY m.occurred_at, m.id"
)


@dataclass(frozen=True, slots=True)
class TraceLine:
    """One line of the receipt: which item, which lot and how much it claims."""

    line_no: int
    sku: str
    lot_code: str | None
    quantity: Quantity


@dataclass(frozen=True, slots=True)
class TraceMove:
    """One movement the receipt caused: when, what kind, where and how much."""

    at: str
    kind: str
    sku: str
    place: str | None
    quantity: Quantity


@dataclass(frozen=True, slots=True)
class ReceiptTrace:
    """One receipt, its lines and the movements recorded under it."""

    number: str
    supplier: str
    status: str
    posted: bool
    lines: list[TraceLine]
    moves: list[TraceMove]
    putaways: list[TraceMove]

    @property
    def claimed(self) -> Quantity:
        """What the lines add up to."""
        total = Quantity.zero()
        for line in self.lines:
            total = total + line.quantity
        return total

    @property
    def moved(self) -> Quantity:
        """What the ledger recorded against the receipt."""
        total = Quantity.zero()
        for move in self.moves:
            total = total + move.quantity
        return total

    @property
    def balanced(self) -> bool:
        """Whether the ledger moved exactly what the lines claim."""
        return self.claimed == self.moved

    @property
    def places(self) -> list[str]:
        """Every place the receipt's stock was put, in the order it first appears."""
        return list(dict.fromkeys(move.place for move in self.putaways if move.place))


def _places(tx: Transaction, identifiers: set[str]) -> dict[str, str]:
    """Location codes by identifier, for the places a receipt touched."""
    if not identifiers:
        return {}
    rows = tx.query_all("SELECT id, code FROM location")
    return {str(row["id"]): str(row["code"]) for row in rows if str(row["id"]) in identifiers}


def trace(tx: Transaction, *, number: str) -> ReceiptTrace:
    """Read one receipt's lines and the stock movements recorded against it."""
    found = receiving.require_by_number(tx, number)
    skus = items.skus_by_id(tx, limit=MAX_ROWS)
    supplier = partners.codes_by_id(tx, limit=MAX_ROWS).get(found.supplier_id, found.supplier_id)
    lines = [
        TraceLine(
            line_no=line.line_no,
            sku=skus.get(line.item_id, line.item_id),
            lot_code=line.lot_code,
            quantity=line.quantity,
        )
        for line in receiving.lines_of(tx, found.id)
    ]
    raw = tx.query_all(MOVES, (found.id,))
    placed = tx.query_all(PUTAWAYS, (found.id,))
    places = _places(
        tx,
        {str(row["location_id"]) for row in raw + placed if row["location_id"]},
    )
    return ReceiptTrace(
        number=found.number,
        supplier=supplier,
        status=found.status.value,
        posted=found.posted_at is not None,
        lines=lines,
        moves=[_move(row, skus, places) for row in raw],
        putaways=[_move(row, skus, places) for row in placed],
    )


def _move(row: sqlite3.Row, skus: dict[str, str], places: dict[str, str]) -> TraceMove:
    """One movement row as the page prints it."""
    return TraceMove(
        at=str(row["occurred_at"]),
        kind=str(row["kind"]),
        sku=skus.get(str(row["item_id"]), str(row["item_id"])),
        place=None if row["location_id"] is None else places.get(str(row["location_id"])),
        quantity=Quantity(int(row["quantity_milli"])),
    )
