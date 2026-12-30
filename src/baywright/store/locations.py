"""Locations: the coordinates stock is stored at.

A location's capacity is held in milli-units, the same unit every quantity uses,
so a capacity check is a comparison rather than a conversion. Coordinates order
the pick list: aisle first, then bay, then level.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.clock import Clock, from_text, to_text
from baywright.coordinates import Located
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.enums import LocationKind, RecordStatus, StorageRequirement
from baywright.spec.location import LocationSpec
from baywright.store import audit, records, stock, support

MAX_HOLDINGS: Final[int] = 500

LOCATION_PREFIX: Final[str] = "loc"


@dataclass(frozen=True, slots=True)
class Location(Located):
    """A stored location record."""

    id: str
    code: str
    kind: LocationKind
    aisle: int
    bay: int
    level: int
    capacity: Quantity
    max_lots: int
    allow_mixed_items: bool
    allow_mixed_lots: bool
    storage_requirement: StorageRequirement | None
    status: RecordStatus
    created_at: datetime
    updated_at: datetime

    def accepts(self, requirement: StorageRequirement) -> bool:
        """Whether this location's environment satisfies an item's requirement.

        A location that declares no environment is an ambient one, not a
        location that takes anything: a chilled item put on an ordinary shelf
        would be spoiled stock that every later report calls healthy.
        """
        provided = self.storage_requirement or StorageRequirement.AMBIENT
        return provided is requirement


def _to_location(row: sqlite3.Row) -> Location:
    requirement = row["storage_requirement"]
    return Location(
        id=str(row["id"]),
        code=str(row["code"]),
        kind=LocationKind(str(row["kind"])),
        aisle=int(row["aisle"]),
        bay=int(row["bay"]),
        level=int(row["level"]),
        capacity=Quantity(int(row["capacity_milli"])),
        max_lots=int(row["max_lots"]),
        allow_mixed_items=bool(row["allow_mixed_items"]),
        allow_mixed_lots=bool(row["allow_mixed_lots"]),
        storage_requirement=None if requirement is None else StorageRequirement(str(requirement)),
        status=RecordStatus(str(row["status"])),
        created_at=from_text(str(row["created_at"])),
        updated_at=from_text(str(row["updated_at"])),
    )


def create(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, spec: LocationSpec
) -> Location:
    """Register a location, refusing a code that is already taken."""
    support.require_unique(tx, table="location", column="code", value=spec.code, field="code")
    location_id = support.audited_insert(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        table="location",
        prefix=LOCATION_PREFIX,
        values={
            "code": spec.code,
            "kind": spec.kind.value,
            "aisle": spec.aisle,
            "bay": spec.bay,
            "level": spec.level,
            "capacity_milli": spec.capacity.milli,
            "max_lots": spec.max_lots,
            "allow_mixed_items": int(spec.allow_mixed_items),
            "allow_mixed_lots": int(spec.allow_mixed_lots),
            "storage_requirement": (
                None if spec.storage_requirement is None else spec.storage_requirement.value
            ),
            "status": spec.status.value,
        },
        detail={"code": spec.code, "kind": spec.kind.value, "coordinate": spec.coordinate},
    )
    return require(tx, location_id)


_RECORDS = records.CodeStore(table="location", entity="location", mapper=_to_location)


def get(tx: Transaction, location_id: str) -> Location | None:
    """The location with this identifier, or ``None``."""
    return _RECORDS.get(tx, location_id)


def require(tx: Transaction, location_id: str) -> Location:
    """The location with this identifier, or a typed not-found error."""
    return _RECORDS.require(tx, location_id)


def find_by_code(tx: Transaction, code: str) -> Location | None:
    """The location with this code, case-insensitive, or ``None``."""
    return _RECORDS.find_by_code(tx, code)


def require_by_code(tx: Transaction, code: str) -> Location:
    """The location with this code, or a typed not-found error."""
    return _RECORDS.require_by_code(tx, code)


def list_locations(
    tx: Transaction,
    *,
    kind: LocationKind | None = None,
    status: RecordStatus | None = None,
    limit: int = 200,
) -> list[Location]:
    """Locations in pick order: aisle, then bay, then level."""
    return _RECORDS.page(
        tx,
        filters=[("kind", support.enum_value(kind)), ("status", support.enum_value(status))],
        order_by="aisle, bay, level, code",
        limit=limit,
    )


set_status = _RECORDS.set_status
"""Block or re-activate a location, recording the previous status."""


def resize(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    location_id: str,
    capacity: Quantity,
) -> Location:
    """Change a location's capacity, refusing a value it already holds more than.

    Capacity is a fact about the building that changes: a bay is re-racked, a level is
    cleared, a pallet size changes. Refusing a capacity below what is already on the shelf
    keeps the occupancy page from showing a location nobody can empty without moving stock
    first, and keeps the audit row an honest record of a figure that was agreed.
    """
    current = require(tx, location_id)
    if not capacity.is_positive():
        raise ConflictError("capacity must be greater than zero", location_id=location_id)
    held = sum(
        entry.quantity.milli
        for entry in stock.on_hand(tx, limit=MAX_HOLDINGS)
        if entry.location_id == location_id
    )
    if held > capacity.milli:
        raise ConflictError(
            "the location already holds more than that",
            location=current.code,
            held=Quantity(held).format(),
            capacity=capacity.format(),
        )
    support.set_column(
        tx,
        table="location",
        identifier=location_id,
        column="capacity_milli",
        value=capacity.milli,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="location.resize",
        entity="location",
        entity_id=location_id,
        detail={"from": current.capacity.format(), "to": capacity.format()},
    )
    return require(tx, location_id)
