"""
Correcting a lot's code or the day it arrived.

Both are typed off a label at the door, and both are wrong sometimes: a code read with a
slash instead of a one, an arrival dated the day it was received rather than the day it was
delivered. Until now neither could be fixed - the lot had to be rejected and received again,
which throws away its movements and leaves the history of a pallet that never existed.

A new code is validated in the shape lot codes take and must not already name another lot of
the same item. A new arrival day is validated as a timestamp. Both changes are audited with
the value they replaced.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.clock import Clock, day_of, local_date, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.spec.base import validate_spec
from baywright.spec.lot import LotSpec
from baywright.store import audit, corrections, lots, support, warehouse

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class LotIdentityChange:
    """One change to a lot's identity: the lot, the field and what it became."""

    code: str
    field: str
    after: str
    changes: tuple[corrections.Revision, ...] = ()


def set_code(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    lot_id: str,
    code: str,
) -> LotIdentityChange:
    """Record a corrected lot code, refusing one another lot of the item already carries."""
    current = lots.require(tx, lot_id)
    spec = validate_spec(
        LotSpec,
        code=code,
        item_id=current.item_id,
        supplier_id=current.supplier_id,
        received_at=current.received_at,
        expires_at=current.expires_at,
        status=current.status,
    )
    taken = lots.find_by_item_and_code(tx, item_id=current.item_id, code=spec.code)
    if taken is not None and taken.id != current.id:
        raise ConflictError(
            "that lot code already belongs to this item",
            code=spec.code,
            lot_id=taken.id,
        )
    support.set_column(
        tx,
        table="lot",
        identifier=current.id,
        column="code",
        value=spec.code,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="lot.code",
        entity="lot",
        entity_id=current.id,
        detail={"before": current.code, "after": spec.code},
    )
    return LotIdentityChange(code=spec.code, field="code", after=spec.code)


def set_received(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    lot_id: str,
    received_at: datetime,
) -> LotIdentityChange:
    """Record the day a lot actually arrived."""
    current = lots.require(tx, lot_id)
    offset = warehouse.offset_hours(tx)
    if day_of(received_at, offset_hours=offset) > local_date(clock, offset_hours=offset):
        raise ConflictError("a lot received day cannot be in the future", field="received")
    spec = validate_spec(
        LotSpec,
        code=current.code,
        item_id=current.item_id,
        supplier_id=current.supplier_id,
        received_at=received_at,
        expires_at=current.expires_at,
        status=current.status,
    )
    support.set_column(
        tx,
        table="lot",
        identifier=current.id,
        column="received_at",
        value=to_text(spec.received_at),
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="lot.received",
        entity="lot",
        entity_id=current.id,
        detail={
            "code": current.code,
            "before": to_text(current.received_at),
            "after": to_text(spec.received_at),
        },
    )
    revised = corrections.received(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        lot_id=lot_id,
        day=day_of(received_at, offset_hours=offset),
    )
    return LotIdentityChange(
        code=current.code,
        field="received",
        after=day_of(spec.received_at, offset_hours=offset).isoformat(),
        changes=tuple(revised),
    )
