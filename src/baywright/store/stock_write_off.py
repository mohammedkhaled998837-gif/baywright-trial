"""
Taking stock off the shelf on purpose.

Stock leaves the building in three ways: it ships, a count finds it missing, or somebody
decides it is gone - damaged, expired, stolen, used as a sample. The first two are
documents; the third had no command, so it was written as a count correction, which says the
shelf disagreed with the book when in fact somebody made a decision.

A write-off states the quantity, the place and the reason, and the ledger records it as an
adjustment with that reason on it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.enums import MoveKind
from baywright.store import locations, stock

REFERENCE: Final[str] = "write-off"


@dataclass(frozen=True, slots=True)
class WriteOff:
    """One write-off that was written: the item, how much, where and why."""

    sku: str
    quantity: Quantity
    place: str
    reason: str


def write_off(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    item_id: str,
    sku: str,
    quantity: Quantity,
    location_code: str,
    reason: str,
    lot_id: str | None = None,
    owner_id: str | None = None,
) -> WriteOff:
    """Take stock off one location, recording the reason it went."""
    place = locations.require_by_code(tx, location_code)
    if not reason.strip():
        raise ConflictError(
            "a write-off needs a reason: it is the record of where the stock went",
            code=place.code,
            sku=sku,
        )
    if quantity.milli <= 0:
        raise ConflictError("a write-off removes a positive quantity", quantity=quantity.format())
    lot_id = stock.source_lot(
        tx, item_id=item_id, location_id=place.id, lot_id=lot_id, owner_id=owner_id
    )
    owner_id = stock.source_owner(
        tx, item_id=item_id, lot_id=lot_id, location_id=place.id, owner_id=owner_id
    )
    stock.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        request=stock.MoveRequest(
            kind=MoveKind.ADJUSTMENT,
            item_id=item_id,
            quantity=Quantity(-quantity.milli),
            reference_type=REFERENCE,
            reference_id=place.id,
            owner_id=owner_id,
            lot_id=lot_id,
            location_id=place.id,
            note=reason,
        ),
    )
    return WriteOff(sku=sku, quantity=quantity, place=place.code, reason=reason)
