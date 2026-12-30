"""Items: the catalogue every other document refers to.

An item is never deleted. It is blocked, which stops new receipts and orders from
naming it, and later archived, which hides it from pick lists while leaving the
history readable. That is why status changes are audited like any other write.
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
from baywright.spec.base import validate_spec
from baywright.spec.enums import HandlingClass, RecordStatus, StorageRequirement, UnitOfMeasure
from baywright.spec.item import ItemSpec
from baywright.store import audit, records, support

ITEM_PREFIX: Final[str] = "itm"


@dataclass(frozen=True, slots=True)
class Item:
    """A stored item record."""

    id: str
    sku: str
    name: str
    uom: UnitOfMeasure
    handling_class: HandlingClass
    storage_requirement: StorageRequirement
    weight_grams: int | None
    units_per_case: int | None
    shelf_life_days: int | None
    status: RecordStatus
    created_at: datetime
    updated_at: datetime
    reorder_point: Quantity | None = None


def _reorder_of(row: sqlite3.Row) -> Quantity | None:
    """The reorder level a row carries, which older queries may not select at all."""
    columns = row.keys()
    if "reorder_point_milli" not in columns or row["reorder_point_milli"] is None:
        return None
    return Quantity(int(row["reorder_point_milli"]))


def _to_item(row: sqlite3.Row) -> Item:
    return Item(
        id=str(row["id"]),
        sku=str(row["sku"]),
        name=str(row["name"]),
        uom=UnitOfMeasure(str(row["uom"])),
        handling_class=HandlingClass(str(row["handling_class"])),
        storage_requirement=StorageRequirement(str(row["storage_requirement"])),
        weight_grams=support.integer_or_none(row["weight_grams"]),
        units_per_case=support.integer_or_none(row["units_per_case"]),
        shelf_life_days=support.integer_or_none(row["shelf_life_days"]),
        status=RecordStatus(str(row["status"])),
        created_at=from_text(str(row["created_at"])),
        updated_at=from_text(str(row["updated_at"])),
        reorder_point=_reorder_of(row),
    )


def set_reorder_point(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    item_id: str,
    point: Quantity | None,
) -> Item:
    """Record the level this item should be reordered at, or clear it.

    ``None`` clears the level rather than setting it to zero: an item nobody has decided
    about is a different fact from an item that should be reordered the moment one leaves,
    and a report that confused the two would chase the wrong line.
    """
    if point is not None and point.milli < 0:
        raise ConflictError("a reorder level cannot be negative", milli=point.milli)
    current = require(tx, item_id)
    support.set_column(
        tx,
        table="item",
        identifier=current.id,
        column="reorder_point_milli",
        value=None if point is None else point.milli,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="reorder-point",
        entity="item",
        entity_id=current.id,
        detail={"sku": current.sku, "milli": None if point is None else point.milli},
    )
    return require(tx, item_id)


def create(tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, spec: ItemSpec) -> Item:
    """Register an item, refusing an SKU that is already in the catalogue."""
    support.require_unique(tx, table="item", column="sku", value=spec.sku, field="sku")
    item_id = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="item",
        prefix=ITEM_PREFIX,
        values={
            "sku": spec.sku,
            "name": spec.name,
            "uom": spec.uom.value,
            "handling_class": spec.handling_class.value,
            "storage_requirement": spec.storage_requirement.value,
            "weight_grams": spec.weight_grams,
            "units_per_case": spec.units_per_case,
            "shelf_life_days": spec.shelf_life_days,
            "status": spec.status.value,
        },
        detail={"sku": spec.sku, "name": spec.name, "uom": spec.uom.value},
    )
    return require(tx, item_id)


_RECORDS = records.CodeStore(table="item", entity="item", mapper=_to_item, code_column="sku")


def get(tx: Transaction, item_id: str) -> Item | None:
    """The item with this identifier, or ``None``."""
    return _RECORDS.get(tx, item_id)


def require(tx: Transaction, item_id: str) -> Item:
    """The item with this identifier, or a typed not-found error."""
    return _RECORDS.require(tx, item_id)


def find_by_sku(tx: Transaction, sku: str) -> Item | None:
    """The item with this SKU, case-insensitive, or ``None``."""
    return _RECORDS.find_by_code(tx, sku)


def require_by_sku(tx: Transaction, sku: str) -> Item:
    """The item with this SKU, or a typed not-found error."""
    return _RECORDS.require_by_code(tx, sku)


def list_items(
    tx: Transaction,
    *,
    status: RecordStatus | None = None,
    limit: int | None = None,
    after_sku: str | None = None,
) -> list[Item]:
    """Items ordered by SKU, optionally filtered by status, paged by SKU."""
    return _RECORDS.page(
        tx,
        filters=[("status", support.enum_value(status))],
        after=("sku", after_sku),
        order_by="sku",
        limit=limit,
    )


set_status = _RECORDS.set_status
"""Change an item's status, recording the previous one."""


def rename(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, item_id: str, name: str
) -> Item:
    """Change the display name, which is what pick lists and invoices print."""
    current = require(tx, item_id)
    spec = validate_spec(ItemSpec, **{**_spec_fields(current), "name": name})
    support.set_column(
        tx,
        table="item",
        identifier=item_id,
        column="name",
        value=spec.name,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="item.rename",
        entity="item",
        entity_id=item_id,
        detail={"from": current.name, "to": spec.name},
    )
    return require(tx, item_id)


def _spec_fields(item: Item) -> dict[str, object]:
    """The item's own fields, ready to re-validate a proposed change."""
    return {
        "sku": item.sku,
        "name": item.name,
        "uom": item.uom,
        "handling_class": item.handling_class,
        "storage_requirement": item.storage_requirement,
        "weight_grams": item.weight_grams,
        "units_per_case": item.units_per_case,
        "shelf_life_days": item.shelf_life_days,
        "status": item.status,
    }


def skus_by_id(tx: Transaction, *, limit: int | None = None) -> dict[str, str]:
    """Every item's SKU by identifier, for a listing that prints SKUs."""
    return {item.id: item.sku for item in list_items(tx, limit=limit)}
