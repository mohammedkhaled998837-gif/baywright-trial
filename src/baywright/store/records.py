"""One table of code-keyed records, read and status-changed the same way.

Items, locations, partners and lots are each a table with an identifier, a
human code and a status. Reading one by identifier, reading one by code and
changing a status are the same three queries against a different table, so they
live here once. A store module keeps its own row mapping, its own create and its
own extra columns, and hands the shared reads to a :class:`CodeStore`.

The table name is checked against the same closed allowlist the write helpers
use, so a caller cannot build an unexpected statement out of a label.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Mapping, Sequence
from enum import Enum
from typing import Generic, Protocol, TypeVar, cast

from baywright.clock import Clock, to_text
from baywright.db.connection import Param, Transaction
from baywright.errors import JsonValue, UnsupportedError
from baywright.ids import IdFactory
from baywright.store import audit, support
from baywright.store.columns import TABLE_COLUMNS


class HasStatus(Protocol):
    """A stored record that carries an identity and a status."""

    @property
    def id(self) -> str: ...

    @property
    def status(self) -> Enum: ...


RecordT = TypeVar("RecordT", bound=HasStatus)
LineT = TypeVar("LineT")


class CodeStore(Generic[RecordT]):
    """The shared reads and the audited status change for one record table."""

    def __init__(
        self,
        *,
        table: str,
        entity: str,
        mapper: Callable[[sqlite3.Row], RecordT],
        code_column: str = "code",
    ) -> None:
        if table not in TABLE_COLUMNS:
            raise UnsupportedError("table is not readable here", table=table)
        self.table = table
        self.entity = entity
        self.code_column = code_column
        self._mapper = mapper

    def get(self, tx: Transaction, identifier: str) -> RecordT | None:
        """The record with this identifier, or ``None``."""
        row = support.fetch_one(tx, table=self.table, identifier=identifier)
        return None if row is None else self._mapper(row)

    def require(self, tx: Transaction, identifier: str) -> RecordT:
        """The record with this identifier, or a typed not-found error."""
        row = support.require_row(tx, table=self.table, identifier=identifier, entity=self.entity)
        return self._mapper(row)

    def find_by_code(self, tx: Transaction, code: str) -> RecordT | None:
        """The record with this code, case-insensitive, or ``None``."""
        row = support.fetch_by_column(
            tx, table=self.table, column=self.code_column, value=code.strip().upper()
        )
        return None if row is None else self._mapper(row)

    def require_by_code(self, tx: Transaction, code: str) -> RecordT:
        """The record with this code, or a typed not-found error."""
        row = support.require_by_column(
            tx,
            table=self.table,
            column=self.code_column,
            value=code.strip().upper(),
            entity=self.entity,
        )
        return self._mapper(row)

    def create_unique(
        self,
        tx: Transaction,
        *,
        ids: IdFactory,
        clock: Clock,
        actor: str,
        code: str,
        prefix: str,
        values: Mapping[str, Param],
        detail: Mapping[str, JsonValue],
    ) -> RecordT:
        """Create one record, refusing a code that is already taken.

        Every numbered document is created this way: the number is checked, the
        row is written with its timestamps and audit entry, and the stored record
        comes back. The column checked is the one this store reads codes from.
        """
        support.require_unique(
            tx, table=self.table, column=self.code_column, value=code, field=self.code_column
        )
        identifier = support.audited_insert(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            table=self.table,
            prefix=prefix,
            values=values,
            detail=detail,
        )
        return self.require(tx, identifier)

    def transition(
        self,
        tx: Transaction,
        *,
        ids: IdFactory,
        clock: Clock,
        actor: str,
        record: RecordT,
        status: Enum,
        action: str,
        extra: Mapping[str, Param] | None = None,
        detail: Mapping[str, JsonValue] | None = None,
    ) -> RecordT:
        """Move one record to a new status, audit it, and return it as stored.

        Every document moves the same way: refuse a change that records nothing,
        write the new status with its timestamp, and record who did it and what
        changed. A caller that also stamps a second column - a receipt's posting
        time, say - passes it as ``extra`` so it lands in the same write.
        """
        support.ensure_status_change(
            current=record.status, requested=status, entity=self.entity, entity_id=record.id
        )
        values: dict[str, Param] = {"status": str(status.value)}
        values.update(extra or {})
        support.update_record(
            tx,
            table=self.table,
            identifier=record.id,
            values={**values, "updated_at": to_text(clock.now())},
        )
        audit.record(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            action=f"{self.entity}.{action}",
            entity=self.table,
            entity_id=record.id,
            detail=detail or audit.status_change(record.status, status),
        )
        return self.require(tx, record.id)

    def page(
        self,
        tx: Transaction,
        *,
        filters: Sequence[tuple[str, object]] = (),
        after: tuple[str, object] | None = None,
        order_by: str,
        limit: int | None,
    ) -> list[RecordT]:
        """Read one page of records, filtered by optional equality columns.

        A filter whose value is ``None`` is not applied, which is how an omitted
        command-line option stays out of the statement instead of matching
        nothing. ``after`` pages by one ordered column, so a listing can walk a
        catalogue without an offset that shifts under it.
        """
        support.check_page_size(limit)
        clauses: list[str] = []
        parameters: list[Param] = []
        for column, value in filters:
            self._check_column(column)
            clauses.append(f"(? IS NULL OR {column} = ?)")
            parameters.extend([cast("Param", value), cast("Param", value)])
        if after is not None:
            column, value = after
            self._check_column(column)
            clauses.append(f"(? IS NULL OR {column} > ?)")
            parameters.extend([cast("Param", value), cast("Param", value)])
        statement = f"SELECT * FROM {self.table} WHERE {' AND '.join(clauses) or '1 = 1'}"  # noqa: S608
        statement += f" ORDER BY {order_by} LIMIT ?"
        rows = tx.query_page(statement, tuple(parameters), limit=limit)
        return [self._mapper(row) for row in rows]

    def _check_column(self, column: str) -> None:
        """Refuse a column this table does not have, before it reaches a statement."""
        if column not in TABLE_COLUMNS[self.table]:
            raise UnsupportedError("column is not readable here", table=self.table, column=column)

    def set_status(
        self,
        tx: Transaction,
        *,
        ids: IdFactory,
        clock: Clock,
        actor: str,
        identifier: str,
        status: Enum,
    ) -> RecordT:
        """Change a record's status, recording the previous one.

        Every store refuses a no-op change and audits the transition the same
        way, so the rule cannot drift between the four record types.
        """
        current = self.require(tx, identifier)
        previous = current.status
        support.ensure_status_change(
            current=previous, requested=status, entity=self.entity, entity_id=identifier
        )
        support.set_column(
            tx,
            table=self.table,
            identifier=identifier,
            column="status",
            value=str(status.value),
            updated_at=to_text(clock.now()),
        )
        audit.record(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            action=f"{self.entity}.status",
            entity=self.entity,
            entity_id=identifier,
            detail=audit.status_change(previous, status),
        )
        return self.require(tx, identifier)


class DocumentStore(Generic[LineT]):
    """A numbered document with numbered lines: a receipt, an order, a count.

    Every document in the warehouse is built the same way: a header with a number
    nobody else may take, lines numbered from one, and a status that says whether
    it still takes lines. The line steps live here so a new document type cannot
    number its lines differently from the one beside it.
    """

    def __init__(
        self,
        *,
        line_table: str,
        parent_column: str,
        entity: str,
        line_mapper: Callable[[sqlite3.Row], LineT],
    ) -> None:
        if line_table not in TABLE_COLUMNS:
            raise UnsupportedError("table is not readable here", table=line_table)
        self.line_table = line_table
        self.parent_column = parent_column
        self.entity = entity
        self._line_mapper = line_mapper

    def add_line(
        self,
        tx: Transaction,
        *,
        ids: IdFactory,
        clock: Clock,
        actor: str,
        header_id: str,
        prefix: str,
        values: Mapping[str, Param],
        detail: Mapping[str, JsonValue],
    ) -> LineT:
        """Append one numbered line to a document and return it as stored."""
        row = dict(values)
        row["line_no"] = self.next_line_no(tx, header_id)
        line_id = support.audited_insert(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            table=self.line_table,
            prefix=prefix,
            values=row,
            detail=detail,
        )
        return self.require_line(tx, line_id)

    def require_line(self, tx: Transaction, line_id: str) -> LineT:
        """The line with this identifier, or a typed not-found error."""
        row = support.require_row(tx, table=self.line_table, identifier=line_id, entity=self.entity)
        return self._line_mapper(row)

    def next_line_no(self, tx: Transaction, header_id: str) -> int:
        """The number the next line of this document takes."""
        row = tx.query_one(
            f"SELECT COALESCE(MAX(line_no), 0) AS last FROM {self.line_table} "  # noqa: S608
            f"WHERE {self.parent_column} = ?",
            (header_id,),
        )
        return 1 if row is None else int(row["last"]) + 1

    def lines_of(self, tx: Transaction, header_id: str, *, limit: int | None = None) -> list[LineT]:
        """The lines of one document, in the order they were added."""
        support.check_page_size(limit)
        rows = tx.query_page(
            f"SELECT * FROM {self.line_table} WHERE {self.parent_column} = ? "  # noqa: S608
            "ORDER BY line_no LIMIT ?",
            (header_id,),
            limit=limit,
        )
        return [self._line_mapper(row) for row in rows]
