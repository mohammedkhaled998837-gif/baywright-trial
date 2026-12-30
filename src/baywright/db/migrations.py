"""Append-only schema migrations.

A migration is never edited once it has shipped: a change to the schema is a new
entry. The runner refuses a list with a gap in its version numbers, applies each
missing version inside its own transaction, and records it only after the
statements succeed, so a failed migration leaves the database exactly where it
was.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from baywright.clock import Clock, to_text
from baywright.db.connection import Database
from baywright.errors import StorageError

LEDGER_TABLE: Final[str] = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    applied_at TEXT NOT NULL
)
"""


@dataclass(frozen=True, slots=True)
class Migration:
    """One version of the schema."""

    version: int
    name: str
    statements: tuple[str, ...]
    rebuilds_parent: bool = False

    def __post_init__(self) -> None:
        if self.version < 1:
            raise StorageError("migration versions start at 1", version=self.version)
        if not self.name.strip():
            raise StorageError("migration needs a name", version=self.version)
        if not self.statements:
            raise StorageError("migration has no statements", version=self.version)


def check_contiguous(migrations: Sequence[Migration]) -> None:
    """Refuse a migration list that skips a version or repeats one."""
    expected = list(range(1, len(migrations) + 1))
    versions = [migration.version for migration in migrations]
    if versions != expected:
        raise StorageError(
            "migration versions must be contiguous from 1",
            expected=expected[-1] if expected else 0,
            found=versions,
        )


def applied_versions(db: Database) -> list[int]:
    """The versions already recorded in the database, oldest first."""
    rows = db.read().query_all("SELECT version FROM schema_migrations ORDER BY version")
    return [int(row["version"]) for row in rows]


def apply_migrations(
    db: Database,
    *,
    clock: Clock,
    migrations: Sequence[Migration],
) -> list[int]:
    """Apply every migration the database has not seen, returning their versions."""
    check_contiguous(migrations)
    db.connection.execute(LEDGER_TABLE)
    seen = set(applied_versions(db))
    unknown = seen - {migration.version for migration in migrations}
    if unknown:
        raise StorageError(
            "database has migrations this build does not know about",
            versions=sorted(unknown),
            hint="upgrade baywright or restore an older backup",
        )
    applied: list[int] = []
    for migration in migrations:
        if migration.version in seen:
            continue
        _apply_one(db, clock, migration)
        applied.append(migration.version)
    return applied


def _apply_one(db: Database, clock: Clock, migration: Migration) -> None:
    """Rebuilding an SQLite parent table requires disabling checks outside BEGIN."""
    if migration.rebuilds_parent:
        db.connection.execute("PRAGMA foreign_keys = OFF")
    try:
        with db.transaction() as tx:
            for statement in migration.statements:
                tx.execute(statement)
            if migration.rebuilds_parent and tx.query_one("PRAGMA foreign_key_check") is not None:
                raise StorageError("migration left a broken foreign key", version=migration.version)
            tx.execute(
                "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                (migration.version, migration.name, to_text(clock.now())),
            )
    finally:
        if migration.rebuilds_parent:
            db.connection.execute("PRAGMA foreign_keys = ON")
