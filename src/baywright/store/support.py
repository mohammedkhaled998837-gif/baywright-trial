"""Small persistence helpers shared by the stores.

One row, read or written by name, with the conflict and not-found cases turned
into typed errors: a duplicate key becomes a message about the field that was
duplicated instead of SQLite's raw ``UNIQUE constraint failed``. The allowlists
that make a table name safe to build into a statement live in
:mod:`baywright.store.columns`.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from datetime import date, datetime, timedelta
from enum import Enum
from typing import Final

from baywright.clock import Clock, from_text, to_text
from baywright.db.connection import Param, Transaction
from baywright.errors import ConflictError, JsonValue, NotFoundError, UnsupportedError
from baywright.ids import IdFactory
from baywright.store import audit
from baywright.store.columns import MUTABLE_COLUMNS, TABLE_COLUMNS, UNIQUE_COLUMNS


def _columns_for(table: str, values: Mapping[str, Param]) -> tuple[str, ...]:
    allowed = TABLE_COLUMNS.get(table)
    if allowed is None:
        raise UnsupportedError("table is not writable through this helper", table=table)
    unknown = set(values) - allowed
    if unknown:
        raise UnsupportedError("column is not writable", table=table, columns=sorted(unknown))
    return tuple(values)


def insert_record(tx: Transaction, *, table: str, values: Mapping[str, Param]) -> None:
    """Insert one row built from an allowlisted table and column set."""
    columns = _columns_for(table, values)
    placeholders = ", ".join("?" for _ in columns)
    statement = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"  # noqa: S608
    tx.execute(statement, tuple(values[column] for column in columns))


def update_record(
    tx: Transaction, *, table: str, identifier: str, values: Mapping[str, Param]
) -> int:
    """Update allowlisted columns of one row and return how many rows changed."""
    columns = _columns_for(table, values)
    mutable = MUTABLE_COLUMNS.get(table, frozenset())
    fixed = set(columns) - mutable - {"updated_at"}
    if fixed:
        raise UnsupportedError("column cannot be updated", table=table, columns=sorted(fixed))
    assignments = ", ".join(f"{column} = ?" for column in columns)
    statement = f"UPDATE {table} SET {assignments} WHERE id = ?"  # noqa: S608
    cursor = tx.execute(statement, (*(values[column] for column in columns), identifier))
    return cursor.rowcount


def require_unique(tx: Transaction, *, table: str, column: str, value: str, field: str) -> None:
    """Refuse a value that is already taken in an allowlisted table column."""
    if (table, column) not in UNIQUE_COLUMNS:
        raise UnsupportedError("uniqueness is not defined here", table=table, column=column)
    row = tx.query_one(f"SELECT id FROM {table} WHERE {column} = ?", (value,))  # noqa: S608
    if row is not None:
        raise ConflictError(f"{field} is already in use", field=field, value=value)


def _read_row(tx: Transaction, table: str, column: str, value: str) -> sqlite3.Row | None:
    """Read one row of an allowlisted table by one of its columns."""
    statement = f"SELECT * FROM {table} WHERE {column} = ?"  # noqa: S608
    return tx.query_one(statement, (value,))


def fetch_one(tx: Transaction, *, table: str, identifier: str) -> sqlite3.Row | None:
    """Read one row by identifier from an allowlisted table."""
    if table not in TABLE_COLUMNS:
        raise UnsupportedError("table is not readable through this helper", table=table)
    return _read_row(tx, table, "id", identifier)


def fetch_by_column(tx: Transaction, *, table: str, column: str, value: str) -> sqlite3.Row | None:
    """Read one row by a unique column from an allowlisted table."""
    if (table, column) not in UNIQUE_COLUMNS:
        raise UnsupportedError("lookup is not defined here", table=table, column=column)
    return _read_row(tx, table, column, value)


def require_row(tx: Transaction, *, table: str, identifier: str, entity: str) -> sqlite3.Row:
    """Read one row by identifier, or raise a not-found error naming the entity."""
    row = fetch_one(tx, table=table, identifier=identifier)
    if row is None:
        raise NotFoundError(f"{entity} does not exist", **{f"{entity}_id": identifier})
    return row


def require_by_column(
    tx: Transaction, *, table: str, column: str, value: str, entity: str
) -> sqlite3.Row:
    """Read one row by a unique column, or raise a not-found error naming the column."""
    row = fetch_by_column(tx, table=table, column=column, value=value)
    if row is None:
        raise NotFoundError(f"no {entity} has this {column}", **{column: value})
    return row


def set_column(
    tx: Transaction,
    *,
    table: str,
    identifier: str,
    column: str,
    value: Param,
    updated_at: str,
) -> int:
    """Set one mutable column and stamp the row's update time."""
    mutable = MUTABLE_COLUMNS.get(table)
    if mutable is None or column not in mutable:
        raise UnsupportedError("column cannot be updated", table=table, column=column)
    statement = f"UPDATE {table} SET {column} = ?, updated_at = ? WHERE id = ?"  # noqa: S608
    cursor = tx.execute(statement, (value, updated_at, identifier))
    return cursor.rowcount


def audited_insert(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    table: str,
    prefix: str,
    values: Mapping[str, Param],
    detail: Mapping[str, JsonValue],
) -> str:
    """Insert one row with a fresh identifier and record the matching audit entry.

    Every store creates records the same way: take an identifier, stamp both
    timestamps from the injected clock, insert, and audit. Keeping that in one
    place means a new record type cannot forget the audit row or the timestamps.
    """
    identifier = ids.new(prefix)
    now = to_text(clock.now())
    row: dict[str, Param] = dict(values)
    row["id"] = identifier
    row["created_at"] = now
    row["updated_at"] = now
    insert_record(tx, table=table, values=row)
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action=f"{table}.create",
        entity=table,
        entity_id=identifier,
        detail=detail,
    )
    return identifier


MAX_PAGE: Final[int] = 500


def check_page_size(limit: int | None) -> int:
    """Refuse a page size outside the range every listing command supports."""
    if limit is None:
        return -1
    if not 1 <= limit <= MAX_PAGE:
        raise ConflictError("page size is out of range", field="limit", value=limit)
    return limit


def text_or_none(value: object) -> str | None:
    """Read a column that may be absent: its text, or nothing."""
    return None if value is None else str(value)


def stamp_or_none(value: object) -> datetime | None:
    """Read a timestamp column that may be absent, in the format the ledger writes."""
    return None if value is None else from_text(str(value))


def integer_or_none(value: int | None) -> int | None:
    """Read an integer column that may be absent."""
    return None if value is None else int(value)


def enum_value(value: Enum | None) -> str | None:
    """The stored text of an optional enum, or ``None`` when the filter is absent."""
    return None if value is None else str(value.value)


def ensure_status_change(*, current: Enum, requested: Enum, entity: str, entity_id: str) -> None:
    """Refuse a status change that would record nothing."""
    if current is requested:
        raise ConflictError(
            f"{entity} already has this status", status=requested.value, entity_id=entity_id
        )


def stamp_on(clock: Clock, on: date | None, *, field: str, offset_hours: int = 0) -> str:
    """The moment to record for an event that may have happened on an earlier day.

    Money arrives when the bank moved it, not when someone typed it in, so a payment,
    a credit or a write-off may be recorded with the day it happened. A day in the
    future is refused: it would put a figure in a report nobody can act on yet, and the
    time of day is taken from the clock so the row still orders against the others.
    """
    now = clock.now()
    if on is None:
        return to_text(now)
    today = (now + timedelta(hours=offset_hours)).date()
    if on > today:
        raise ConflictError(
            "a recorded day cannot be in the future", field=field, day=on.isoformat()
        )
    return to_text(now + (on - today))
