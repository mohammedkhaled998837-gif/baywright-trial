"""
Moving stock from one location to another.

Putaway moves stock off the dock and into a shelf; nothing moves it between two shelves.
That gap is where the workarounds live: a count correction used to shift stock, or a pick
and a re-receipt, both of which write a history that never happened. A transfer is what
actually occurred, and it should read that way.

Both legs are written under one reference, so the item's total does not change and the
ledger shows one movement rather than two unrelated ones.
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
from baywright.store import locations, putaway, stock

REFERENCE: Final[str] = "transfer"


@dataclass(frozen=True, slots=True)
class Transfer:
    """One transfer that was written: the item, how much, from where and to where."""

    sku: str
    quantity: Quantity
    source: str
    target: str


def transfer(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    item_id: str,
    sku: str,
    quantity: Quantity,
    source_code: str,
    target_code: str,
    lot_id: str | None = None,
    infer_lot: bool = True,
    owner_id: str | None = None,
    note: str | None = None,
) -> Transfer:
    """Move stock from one location to another, writing both legs of the move."""
    if quantity.milli <= 0:
        raise ConflictError("a transfer moves a positive quantity", quantity=quantity.format())
    source = locations.require_by_code(tx, source_code)
    target = locations.require_by_code(tx, target_code)
    if source.id == target.id:
        raise ConflictError("a transfer needs two different locations", code=source_code)
    if infer_lot:
        lot_id = stock.source_lot(
            tx, item_id=item_id, location_id=source.id, lot_id=lot_id, owner_id=owner_id
        )
    owner_id = stock.source_owner(
        tx, item_id=item_id, lot_id=lot_id, location_id=source.id, owner_id=owner_id
    )
    if target.kind.stores_stock:
        putaway.target_for(
            tx, item_id=item_id, lot_id=lot_id, quantity=quantity, location_id=target.id
        )
    for place_id, signed in ((source.id, -quantity.milli), (target.id, quantity.milli)):
        stock.record(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            request=stock.MoveRequest(
                kind=MoveKind.TRANSFER,
                item_id=item_id,
                quantity=Quantity(signed),
                reference_type=REFERENCE,
                reference_id=f"{source.id}|{target.id}",
                owner_id=owner_id,
                lot_id=lot_id,
                location_id=place_id,
                note=note,
            ),
        )
    return Transfer(
        sku=sku,
        quantity=quantity,
        source=source.code,
        target=target.code,
    )
