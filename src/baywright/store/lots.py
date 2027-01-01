"""Lots: the stock that arrived on one delivery.

A lot is only meaningful next to an item, so creating one checks the item exists
and is usable, and checks that the supplier, when named, is an active supplier.
Those checks live here rather than in the caller because a lot created by an
import and a lot created at the counter must obey the same rules.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.clock import Clock, day_of, from_text, local_date, optional_text, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError, InvariantError, NotFoundError
from baywright.ids import IdFactory
from baywright.spec.base import validate_spec
from baywright.spec.enums import LotStatus, PartnerRole, RecordStatus
from baywright.spec.lot import LotSpec
from baywright.store import audit, records, support, warehouse
from baywright.store import items as item_store
from baywright.store import partners as partner_store

LOT_PREFIX: Final[str] = "lot"


@dataclass(frozen=True, slots=True)
class Lot:
    """A stored lot record."""

    id: str
    code: str
    item_id: str
    supplier_id: str | None
    received_at: datetime
    expires_at: datetime | None
    status: LotStatus
    created_at: datetime
    updated_at: datetime
    hold_at: datetime | None = None
    hold_reason: str | None = None


def _hold_of(row: sqlite3.Row) -> tuple[datetime | None, str | None]:
    """The hold a lot row carries, which older queries may not select at all."""
    columns = row.keys()
    if "hold_at" not in columns or row["hold_at"] is None:
        return None, None
    reason = row["hold_reason"] if "hold_reason" in columns else None
    return from_text(str(row["hold_at"])), support.text_or_none(reason)


def _to_lot(row: sqlite3.Row) -> Lot:
    expires = row["expires_at"]
    return Lot(
        id=str(row["id"]),
        code=str(row["code"]),
        item_id=str(row["item_id"]),
        supplier_id=support.text_or_none(row["supplier_id"]),
        received_at=from_text(str(row["received_at"])),
        expires_at=None if expires is None else from_text(str(expires)),
        status=LotStatus(str(row["status"])),
        hold_at=_hold_of(row)[0],
        hold_reason=_hold_of(row)[1],
        created_at=from_text(str(row["created_at"])),
        updated_at=from_text(str(row["updated_at"])),
    )


def create(tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, spec: LotSpec) -> Lot:
    """Register a lot, refusing a duplicate code for the same item."""
    offset = warehouse.offset_hours(tx)
    if day_of(spec.received_at, offset_hours=offset) > local_date(clock, offset_hours=offset):
        raise ConflictError("a lot received day cannot be in the future", field="received")
    item = item_store.require(tx, spec.item_id)
    if item.status is not RecordStatus.ACTIVE:
        raise InvariantError(
            "item is not active, so it cannot receive stock",
            item_id=item.id,
            status=item.status.value,
        )
    if spec.supplier_id is not None:
        supplier = partner_store.require(tx, spec.supplier_id)
        if not supplier.has_role(PartnerRole.SUPPLIER):
            raise InvariantError(
                "partner does not act as a supplier",
                partner_id=supplier.id,
                roles=[role.value for role in supplier.roles],
            )
        if supplier.status is not RecordStatus.ACTIVE:
            raise InvariantError(
                "supplier is not active", partner_id=supplier.id, status=supplier.status.value
            )
    if find_by_item_and_code(tx, item_id=spec.item_id, code=spec.code) is not None:
        raise ConflictError(
            "lot code is already used for this item", item_id=spec.item_id, code=spec.code
        )
    lot_id = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="lot",
        prefix=LOT_PREFIX,
        values={
            "code": spec.code,
            "item_id": spec.item_id,
            "supplier_id": spec.supplier_id,
            "received_at": to_text(spec.received_at),
            "expires_at": optional_text(spec.expires_at),
            "status": spec.status.value,
        },
        detail={
            "code": spec.code,
            "item_id": spec.item_id,
            "expires_at": optional_text(spec.expires_at),
        },
    )
    return require(tx, lot_id)


_RECORDS = records.CodeStore(table="lot", entity="lot", mapper=_to_lot)


def get(tx: Transaction, lot_id: str) -> Lot | None:
    """The lot with this identifier, or ``None``."""
    return _RECORDS.get(tx, lot_id)


def require(tx: Transaction, lot_id: str) -> Lot:
    """The lot with this identifier, or a typed not-found error."""
    return _RECORDS.require(tx, lot_id)


def find_by_item_and_code(tx: Transaction, *, item_id: str, code: str) -> Lot | None:
    """The lot of this item with this code, or ``None``."""
    row = tx.query_one(
        "SELECT * FROM lot WHERE item_id = ? AND code = ?", (item_id, code.strip().upper())
    )
    return None if row is None else _to_lot(row)


def find_by_code(tx: Transaction, code: str) -> list[Lot]:
    """Every lot carrying this code, which is unique per item and not across the warehouse."""
    rows = tx.query_all(
        "SELECT * FROM lot WHERE code = ? ORDER BY received_at", (code.strip().upper(),)
    )
    return [_to_lot(row) for row in rows]


def resolve(tx: Transaction, reference: str) -> Lot:
    """A lot named by its identifier or by its code, refusing an ambiguous code.

    An operator holding a pallet reads the code off the label, not the identifier, so the
    hold commands accept either. Two items can carry the same lot code - the code is the
    supplier's, and two suppliers do not agree on numbering - and in that case the identifier
    is the only thing that says which pallet is meant, so the refusal asks for it.
    """
    found = get(tx, reference)
    if found is not None:
        return found
    matches = find_by_code(tx, reference)
    if not matches:
        raise NotFoundError("lot does not exist", reference=reference)
    if len(matches) > 1:
        raise ConflictError(
            "that lot code belongs to more than one item; give the lot identifier",
            code=reference,
            lots=[lot.id for lot in matches],
        )
    return matches[0]


def list_lots(
    tx: Transaction,
    *,
    item_id: str | None = None,
    supplier_id: str | None = None,
    expiring_before: datetime | None = None,
    status: LotStatus | None = None,
    limit: int | None = None,
) -> list[Lot]:
    """Lots in expiry order, with lots that never expire last."""
    support.check_page_size(limit)
    statement = (
        "SELECT * FROM lot "
        "WHERE (? IS NULL OR item_id = ?) "
        "AND (? IS NULL OR supplier_id = ?) "
        "AND (? IS NULL OR status = ?) "
        "AND (? IS NULL OR (expires_at IS NOT NULL AND expires_at <= ?)) "
        "ORDER BY expires_at IS NULL, expires_at, received_at, code LIMIT ?"
    )
    parameters = (
        item_id,
        item_id,
        supplier_id,
        supplier_id,
        support.enum_value(status),
        support.enum_value(status),
        None if expiring_before is None else to_text(expiring_before),
        None if expiring_before is None else to_text(expiring_before),
    )
    return [_to_lot(row) for row in tx.query_page(statement, parameters, limit=limit)]


set_status = _RECORDS.set_status
"""Put a lot on hold, release it, or reject it, recording the previous status."""


def hold(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    lot_id: str,
    reason: str,
) -> Lot:
    """Take a lot out of circulation and write down why.

    The status is what stops allocation; the reason is what lets somebody decide what to do
    with the pallet. Holding a lot that is already on hold rewrites the reason and the day,
    because the latest decision is the one that stands, and it does not touch a rejected lot:
    rejected is a stronger state, and quietly softening it would put bad stock back in play.
    """
    text = reason.strip()
    if not text:
        raise ConflictError("a hold needs a reason the next person can read")
    current = require(tx, lot_id)
    if current.status is not LotStatus.HOLD:
        set_status(
            tx, ids=ids, clock=clock, actor=actor, identifier=current.id, status=LotStatus.HOLD
        )
    moment = to_text(clock.now())
    for column, value in (("hold_at", moment), ("hold_reason", text)):
        support.set_column(
            tx,
            table="lot",
            identifier=current.id,
            column=column,
            value=value,
            updated_at=moment,
        )
    return require(tx, lot_id)


def release(tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, lot_id: str) -> Lot:
    """Put a held lot back into circulation and clear the reason with it.

    A rejected lot is not released this way: rejection is a judgement about the stock itself,
    and lifting it is a different decision with its own command.
    """
    current = require(tx, lot_id)
    if current.status is LotStatus.REJECTED:
        raise ConflictError("a rejected lot is not released", lot_id=current.id)
    if current.status is not LotStatus.HOLD:
        return current
    set_status(
        tx, ids=ids, clock=clock, actor=actor, identifier=current.id, status=LotStatus.AVAILABLE
    )
    moment = to_text(clock.now())
    for column in ("hold_at", "hold_reason"):
        support.set_column(
            tx,
            table="lot",
            identifier=current.id,
            column=column,
            value=None,
            updated_at=moment,
        )
    return require(tx, lot_id)


def extend_expiry(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    lot_id: str,
    expires_at: datetime,
) -> Lot:
    """Record a corrected expiry date, which a supplier may reissue."""
    current = require(tx, lot_id)
    spec = validate_spec(
        LotSpec,
        code=current.code,
        item_id=current.item_id,
        supplier_id=current.supplier_id,
        received_at=current.received_at,
        expires_at=expires_at,
        status=current.status,
    )
    if spec.expires_at is None:
        raise ConflictError("an expiry correction needs a date", lot_id=lot_id)
    support.set_column(
        tx,
        table="lot",
        identifier=lot_id,
        column="expires_at",
        value=to_text(spec.expires_at),
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="lot.expiry",
        entity="lot",
        entity_id=lot_id,
        detail={
            "from": None if current.expires_at is None else to_text(current.expires_at),
            "to": to_text(spec.expires_at),
        },
    )
    return require(tx, lot_id)


def require_by_item_and_code(tx: Transaction, *, item_id: str, code: str) -> Lot:
    """The lot of this item with this code, or a typed not-found error.

    A lot code repeats across items, so the item is part of the identity: asking
    for a code alone would be ambiguous the moment two suppliers print the same
    one.
    """
    lot = find_by_item_and_code(tx, item_id=item_id, code=code)
    if lot is None:
        raise NotFoundError("no lot of this item has that code", item_id=item_id, code=code)
    return lot
