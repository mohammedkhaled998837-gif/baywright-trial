"""The warehouse record: one facility per database.

A database holds exactly one warehouse. That keeps every coordinate, tariff and
report unambiguous: there is no "which site" column to forget in a WHERE clause,
and a second facility is a second database, which is also how an operator
separates two sites' books.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from typing import Final

from baywright.clock import Clock, day_of, from_text, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError, InputError
from baywright.ids import IdFactory
from baywright.store import audit

WAREHOUSE_PREFIX: Final[str] = "whs"
_CODE = re.compile(r"^[A-Z0-9][A-Z0-9-]{0,15}$")
MAX_NAME: Final[int] = 120


@dataclass(frozen=True, slots=True)
class Warehouse:
    """The facility this database describes."""

    id: str
    code: str
    name: str
    timezone_offset_hours: int
    created_at: datetime
    updated_at: datetime


def validate_code(code: str) -> str:
    """Check a short facility code such as ``MAIN`` or ``DC-2``."""
    cleaned = code.strip().upper()
    if not _CODE.match(cleaned):
        raise InputError(
            "warehouse code must be 1-16 characters of A-Z, 0-9 or dash",
            field="code",
            value=code,
        )
    return cleaned


def validate_name(name: str) -> str:
    cleaned = name.strip()
    if not cleaned:
        raise InputError("warehouse name cannot be blank", field="name")
    if len(cleaned) > MAX_NAME:
        raise InputError("warehouse name is too long", field="name", limit=MAX_NAME)
    return cleaned


def _row_to_warehouse(row: sqlite3.Row) -> Warehouse:
    return Warehouse(
        id=str(row["id"]),
        code=str(row["code"]),
        name=str(row["name"]),
        timezone_offset_hours=int(row["timezone_offset_hours"]),
        created_at=from_text(str(row["created_at"])),
        updated_at=from_text(str(row["updated_at"])),
    )


def calendar_day(tx: Transaction, moment: datetime) -> date:
    """Date of an event on this warehouse's calendar."""
    return day_of(moment, offset_hours=offset_hours(tx))


def offset_hours(tx: Transaction | None) -> int:
    """How far the warehouse's own calendar sits from UTC.

    Every rule that compares an instant to a day asks this, so the day it compares against is the
    day the warehouse worked and not the day UTC happened to be on.
    """
    if tx is None:
        return 0
    try:
        record = get(tx)
    except AttributeError:  # pragma: no cover - a test double with no query method
        return 0
    return 0 if record is None else record.timezone_offset_hours


def get(tx: Transaction) -> Warehouse | None:
    """The warehouse record, or ``None`` when the database has not been set up."""
    row = tx.query_one("SELECT * FROM warehouse ORDER BY created_at LIMIT 1")
    return None if row is None else _row_to_warehouse(row)


def create(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    code: str,
    name: str,
    timezone_offset_hours: int = 0,
) -> Warehouse:
    """Create the warehouse record. A database holds one, so a second call is a conflict."""
    if get(tx) is not None:
        raise ConflictError("this database already has a warehouse")
    cleaned_code = validate_code(code)
    cleaned_name = validate_name(name)
    if not -12 <= timezone_offset_hours <= 14:
        raise InputError(
            "timezone offset must be between -12 and 14 hours",
            field="timezone_offset_hours",
            value=timezone_offset_hours,
        )
    warehouse_id = ids.new(WAREHOUSE_PREFIX)
    now = to_text(clock.now())
    tx.execute(
        """
        INSERT INTO warehouse (id, code, name, timezone_offset_hours, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (warehouse_id, cleaned_code, cleaned_name, timezone_offset_hours, now, now),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="warehouse.create",
        entity="warehouse",
        entity_id=warehouse_id,
        detail={"code": cleaned_code, "name": cleaned_name},
    )
    created = get(tx)
    if created is None:  # pragma: no cover - the insert above either commits or raises
        raise ConflictError("warehouse insert did not persist")
    return created


def rename(tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, name: str) -> Warehouse:
    """Change the facility name, keeping the code and the history intact."""
    current = get(tx)
    if current is None:
        raise ConflictError("this database has no warehouse yet")
    cleaned = validate_name(name)
    tx.execute(
        "UPDATE warehouse SET name = ?, updated_at = ? WHERE id = ?",
        (cleaned, to_text(clock.now()), current.id),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="warehouse.rename",
        entity="warehouse",
        entity_id=current.id,
        detail={"from": current.name, "to": cleaned},
    )
    updated = get(tx)
    if updated is None:  # pragma: no cover - the row exists, the update cannot delete it
        raise ConflictError("warehouse disappeared during rename")
    return updated
