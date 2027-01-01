"""The SQLite connection and its transaction boundary.

Two rules make the ledger trustworthy. First, every multi-row write runs inside
one explicit transaction opened with ``BEGIN IMMEDIATE``, so a check-then-write
rule re-reads its inputs under the write lock instead of racing another process.
Second, the connection is opened with foreign keys enforced and in WAL mode, so a
reader never blocks the writer and a crash cannot leave a half-applied write.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Final

from baywright.errors import StorageError

BUSY_TIMEOUT_MS: Final[int] = 5000
FILE_MODE: Final[int] = 0o600

Param = str | int | float | bytes | None
Params = Sequence[Param]


def open_connection(path: Path, *, create: bool) -> sqlite3.Connection:
    """Open a SQLite connection with the pragmas Baywright depends on."""
    if create:
        path.parent.mkdir(parents=True, exist_ok=True)
        existed = path.exists()
        connection = sqlite3.connect(path, isolation_level=None)
        if not existed:
            path.chmod(FILE_MODE)
    else:
        if not path.exists():
            raise StorageError(
                "database does not exist",
                path=str(path),
                hint="run 'bay init' to create it",
            )
        connection = sqlite3.connect(path, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA synchronous = NORMAL")
    return connection


def open_read_only(path: Path) -> sqlite3.Connection:
    """Open an existing database without writing to it.

    Used to inspect a copy - a backup, a snapshot somebody sent - because the
    normal opener sets the journal mode, which rewrites the file's header and
    would change the hash the copy is being checked against.
    """
    if not path.exists():
        raise StorageError(
            "database does not exist",
            path=str(path),
            hint="run 'bay init' to create it",
        )
    uri = f"{path.resolve().as_uri()}?mode=ro"
    connection = sqlite3.connect(uri, uri=True, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    return connection


@dataclass(slots=True)
class Transaction:
    """A write scope. Reads inside it see the writes made before them."""

    connection: sqlite3.Connection
    depth: int = field(default=0)
    truncated: bool = False
    report_day: date | None = None

    def _guarded(self, sql: str, parameters: object, *, many: bool) -> sqlite3.Cursor:
        """Run a statement, translating SQLite failures into typed storage errors."""
        try:
            if many:
                return self.connection.executemany(sql, parameters)  # type: ignore[arg-type]
            return self.connection.execute(sql, parameters)  # type: ignore[arg-type]
        except sqlite3.IntegrityError as exc:
            raise StorageError("write rejected by the database", reason=str(exc)) from exc
        except sqlite3.DatabaseError as exc:
            raise StorageError("database refused the statement", reason=str(exc)) from exc

    def execute(self, sql: str, params: Params = ()) -> sqlite3.Cursor:
        """Run one statement, raising :class:`StorageError` when SQLite refuses it."""
        return self._guarded(sql, params, many=False)

    def executemany(self, sql: str, rows: Sequence[Params]) -> int:
        """Run one statement per parameter set and return how many were written."""
        if not rows:
            return 0
        cursor = self._guarded(sql, tuple(rows), many=True)
        return max(cursor.rowcount, 0)

    def query_all(self, sql: str, params: Params = ()) -> list[sqlite3.Row]:
        return list(self.connection.execute(sql, params).fetchall())

    def query_page(self, sql: str, params: Params = (), *, limit: int | None) -> list[sqlite3.Row]:
        """Read the full result unless the caller explicitly requested a page.

        A page probes one extra row so a result exactly at its limit does not
        claim to be truncated. SQLite's negative LIMIT means all rows.
        """
        if limit is None:
            return self.query_all(sql, (*params, -1))
        rows = self.query_all(sql, (*params, limit + 1))
        if len(rows) > limit:
            self.truncated = True
            rows.pop()
        return rows

    def query_one(self, sql: str, params: Params = ()) -> sqlite3.Row | None:
        row: sqlite3.Row | None = self.connection.execute(sql, params).fetchone()
        return row

    def count(self, sql: str, params: Params = ()) -> int:
        row = self.query_one(sql, params)
        if row is None:
            return 0
        return int(row[0])

    def query_all_in(
        self, sql: str, values: Sequence[str], params: Params = ()
    ) -> list[sqlite3.Row]:
        """Run a query whose IN-list is bound as one JSON parameter.

        SQLite's ``json_each`` expands the array server-side, so a list of a
        thousand identifiers stays one bound parameter and one statement.
        """
        return self.query_all(sql, (*params, json.dumps(list(values))))


@dataclass(slots=True)
class Database:
    """An open database, and the only place that starts a transaction."""

    path: Path
    connection: sqlite3.Connection
    _transaction: Transaction | None = None
    _reader: Transaction = field(init=False)

    def __post_init__(self) -> None:
        self._reader = Transaction(connection=self.connection)

    @classmethod
    def open(cls, path: Path, *, create: bool = False) -> Database:
        return cls(path=path, connection=open_connection(path, create=create))

    @classmethod
    def open_read_only(cls, path: Path) -> Database:
        """Open an existing database for inspection, without changing the file."""
        return cls(path=path, connection=open_read_only(path))

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> Database:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    @property
    def in_transaction(self) -> bool:
        return self._transaction is not None and self._transaction.depth > 0

    @contextmanager
    def transaction(self) -> Iterator[Transaction]:
        """Open the outermost write scope, or join the one already open.

        A nested call joins the outer transaction instead of starting a second
        one, so a store method can be called on its own or as part of a larger
        command without changing atomicity.
        """
        if self._transaction is not None and self._transaction.depth > 0:
            self._transaction.depth += 1
            try:
                yield self._transaction
            finally:
                self._transaction.depth -= 1
            return
        scope = Transaction(connection=self.connection, depth=1)
        self._transaction = scope
        try:
            self.connection.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            self._transaction = None
            raise StorageError("could not open a write transaction", reason=str(exc)) from exc
        try:
            yield scope
        except BaseException:
            self.connection.execute("ROLLBACK")
            raise
        else:
            self.connection.execute("COMMIT")
        finally:
            self._transaction = None

    def read(self) -> Transaction:
        """A read-only view of the same connection, for queries outside a write."""
        return self._reader

    def is_writable(self) -> bool:
        """Whether this process can take the write lock right now."""
        try:
            self.connection.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError:
            return False
        self.connection.execute("ROLLBACK")
        return True

    def require_schema(self, minimum_version: int) -> None:
        """Refuse to work against a database older than this build understands."""
        row = self.read().query_one(
            "SELECT COALESCE(MAX(version), 0) AS version FROM schema_migrations"
        )
        current = 0 if row is None else int(row["version"])
        if current < minimum_version:
            raise StorageError(
                "database schema is out of date",
                current=current,
                required=minimum_version,
                hint="run 'bay migrate'",
            )
