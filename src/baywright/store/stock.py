"""The stock ledger: the only place a quantity is allowed to live.

Every change to what the warehouse holds is one row in ``stock_move``. A move
names the item, the lot, the location and a signed quantity in milli-units, and
nothing ever edits or deletes one: a correction is another move. "How much is
where" is therefore a sum, which is why a receipt, a putaway and a later
correction cannot disagree about the total.

A location of ``None`` means stock that has been posted but not yet put away.
That is real stock on the dock, so it is summed and reported like any other.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.clock import Clock, from_text, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.enums import LotStatus, MoveKind
from baywright.store import support

MOVE_PREFIX: Final[str] = "mov"


@dataclass(frozen=True, slots=True)
class StockMove:
    """One ledger row: a signed quantity of one item, lot and location."""

    id: str
    occurred_at: datetime
    kind: MoveKind
    item_id: str
    lot_id: str | None
    location_id: str | None
    quantity: Quantity
    reference_type: str
    reference_id: str
    note: str | None


@dataclass(frozen=True, slots=True)
class MoveRequest:
    """One movement of stock: what, how much, where to, and what caused it.

    A move has nine facts and every caller has the same nine, so they travel as
    one record. A caller cannot then forget the reference that explains the move,
    and a new kind of movement does not widen a nine-argument signature.
    """

    kind: MoveKind
    item_id: str
    quantity: Quantity
    reference_type: str
    reference_id: str
    lot_id: str | None = None
    location_id: str | None = None
    note: str | None = None


@dataclass(frozen=True, slots=True)
class OnHand:
    """The summed quantity of one item, lot and location.

    The lot's expiry, arrival and status travel with the row because every
    decision about which stock to take - allocation, putaway ranking, expiry
    reports - needs them, and reading them once here beats a lookup per row.
    """

    item_id: str
    lot_id: str | None
    location_id: str | None
    quantity: Quantity
    expires_at: datetime | None = None
    received_at: datetime | None = None
    lot_status: LotStatus | None = None

    @property
    def is_placed(self) -> bool:
        """Whether this stock sits in a location rather than on the dock."""
        return self.location_id is not None


def _to_on_hand(row: sqlite3.Row) -> OnHand:
    """One summed row as the on-hand record both reads return."""
    expires_at = row["expires_at"]
    received_at = row["received_at"]
    status = row["lot_status"]
    return OnHand(
        item_id=str(row["item_id"]),
        lot_id=support.text_or_none(row["lot_id"]),
        location_id=support.text_or_none(row["location_id"]),
        quantity=Quantity(int(row["quantity_milli"])),
        expires_at=None if expires_at is None else from_text(str(expires_at)),
        received_at=None if received_at is None else from_text(str(received_at)),
        lot_status=None if status is None else LotStatus(str(status)),
    )


def _to_move(row: sqlite3.Row) -> StockMove:
    return StockMove(
        id=str(row["id"]),
        occurred_at=from_text(str(row["occurred_at"])),
        kind=MoveKind(str(row["kind"])),
        item_id=str(row["item_id"]),
        lot_id=support.text_or_none(row["lot_id"]),
        location_id=support.text_or_none(row["location_id"]),
        quantity=Quantity(int(row["quantity_milli"])),
        reference_type=str(row["reference_type"]),
        reference_id=str(row["reference_id"]),
        note=support.text_or_none(row["note"]),
    )


def record(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, request: MoveRequest
) -> StockMove:
    """Write one ledger row and the audit entry that explains it.

    A zero quantity is refused: a move that changes nothing would only make the
    ledger harder to read. A negative quantity is how stock leaves the building, and a move out of a
    named place is checked here, against the ledger, so every writer of a move inherits the refusal
    instead of comparing quantities itself: a transfer, a write-off, a pick and a shipment all leave
    through this one door.
    """
    if request.quantity.is_zero():
        raise ConflictError("a move must change the quantity", item_id=request.item_id)
    if request.quantity.milli < 0 and request.location_id is not None:
        require_held(
            tx,
            item_id=request.item_id,
            quantity=Quantity(-request.quantity.milli),
            code=request.note or request.reference_type or request.location_id,
            location_id=request.location_id,
            lot_id=request.lot_id,
        )
    move_id = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="stock_move",
        prefix=MOVE_PREFIX,
        values={
            "occurred_at": to_text(clock.now()),
            "kind": request.kind.value,
            "item_id": request.item_id,
            "lot_id": request.lot_id,
            "location_id": request.location_id,
            "quantity_milli": request.quantity.milli,
            "reference_type": request.reference_type,
            "reference_id": request.reference_id,
            "note": request.note,
        },
        detail={
            "kind": request.kind.value,
            "item_id": request.item_id,
            "quantity": request.quantity.format(),
            "location_id": request.location_id,
        },
    )
    return require(tx, move_id)


def get(tx: Transaction, move_id: str) -> StockMove | None:
    """The move with this identifier, or ``None``."""
    row = support.fetch_one(tx, table="stock_move", identifier=move_id)
    return None if row is None else _to_move(row)


def require(tx: Transaction, move_id: str) -> StockMove:
    """The move with this identifier, or a typed not-found error."""
    row = support.require_row(tx, table="stock_move", identifier=move_id, entity="stock move")
    return _to_move(row)


def moves_for(
    tx: Transaction, *, reference_type: str, reference_id: str, limit: int = 500
) -> list[StockMove]:
    """Every move one document wrote, in the order it wrote them."""
    support.check_page_size(limit)
    rows = tx.query_all(
        "SELECT * FROM stock_move WHERE reference_type = ? AND reference_id = ? "
        "ORDER BY occurred_at, id LIMIT ?",
        (reference_type, reference_id, limit),
    )
    return [_to_move(row) for row in rows]


def on_hand(
    tx: Transaction,
    *,
    item_id: str | None = None,
    lot_id: str | None = None,
    location_id: str | None = None,
    unplaced_only: bool = False,
    limit: int = 500,
) -> list[OnHand]:
    """The summed stock, optionally narrowed to one item, lot or location."""
    support.check_page_size(limit)
    statement = (
        "SELECT item_id, lot_id, location_id, quantity_milli, expires_at, received_at, lot_status "
        "FROM stock_on_hand "
        "WHERE (? IS NULL OR item_id = ?) "
        "AND (? IS NULL OR lot_id = ?) "
        "AND (? IS NULL OR location_id = ?) "
        "AND (? = 0 OR location_id IS NULL) "
        "ORDER BY item_id, location_id IS NOT NULL, location_id, lot_id LIMIT ?"
    )
    parameters = (
        item_id,
        item_id,
        lot_id,
        lot_id,
        location_id,
        location_id,
        1 if unplaced_only else 0,
        limit,
    )
    return [_to_on_hand(row) for row in tx.query_all(statement, parameters)]


def by_location(tx: Transaction, *, limit: int = 5000) -> dict[str, list[OnHand]]:
    """Every placed on-hand row, grouped by location, in one query.

    Putaway ranks every location in the warehouse, so it needs the whole picture
    rather than one query per location: a warehouse with a thousand locations
    would otherwise cost a thousand round trips to answer one question. This is
    the one read that is not a page, so it carries its own bound.
    """
    rows = tx.query_all(
        "SELECT item_id, lot_id, location_id, quantity_milli, expires_at, received_at, lot_status "
        "FROM stock_on_hand "
        "WHERE location_id IS NOT NULL ORDER BY location_id, item_id, lot_id LIMIT ?",
        (limit,),
    )
    grouped: dict[str, list[OnHand]] = {}
    for row in rows:
        entry = _to_on_hand(row)
        grouped.setdefault(entry.location_id or "", []).append(entry)
    return grouped


def require_held(
    tx: Transaction,
    *,
    item_id: str,
    quantity: Quantity,
    code: str,
    location_id: str,
    lot_id: str | None = None,
) -> Quantity:
    """The quantity held at one place, refusing to take more than is there.

    A transfer and a write-off both take stock out of a place, and both compared the ledger with the
    quantity themselves. The comparison lives here, beside the ledger it reads, so a third path that
    takes stock out inherits the refusal instead of copying it.
    """
    held = quantity_of(tx, item_id=item_id, lot_id=lot_id, location_id=location_id)
    if held.milli < quantity.milli:
        raise ConflictError(
            "that location does not hold this much",
            code=code,
            held=held.format(),
            asked=quantity.format(),
        )
    return held


def quantity_of(
    tx: Transaction, *, item_id: str, lot_id: str | None = None, location_id: str | None = None
) -> Quantity:
    """The summed quantity of one item, optionally at one lot and one location.

    Reads the same view every listing reads, so "how much is here" has one
    definition: the sum of the ledger, grouped by item, lot and location.
    """
    row = tx.query_one(
        "SELECT COALESCE(SUM(quantity_milli), 0) AS total FROM stock_on_hand "
        "WHERE item_id = ? AND (? IS NULL OR lot_id = ?) AND (? IS NULL OR location_id = ?)",
        (item_id, lot_id, lot_id, location_id, location_id),
    )
    return Quantity(0 if row is None else int(row["total"]))


__all__ = [
    "MOVE_PREFIX",
    "OnHand",
    "StockMove",
    "get",
    "moves_for",
    "on_hand",
    "quantity_of",
    "record",
]
