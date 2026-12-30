"""Whole-database backups, and a restore that refuses to guess.

A backup is the SQLite file plus a manifest beside it: the file's SHA-256, its
size, the schema version, and the row count of every table. The manifest is what
makes a restore checkable. Before anything is replaced, the restore recomputes
the hash, reopens the file read-only, and compares the counts it finds with the
counts the manifest recorded - so a truncated copy, a file edited by hand, or a
backup taken by a different version is refused instead of quietly becoming the
warehouse's only copy.

The snapshot itself is taken with ``VACUUM INTO``, which writes a consistent
single-file copy of a live database: no half-written pages, and no need to stop
the process that is using it.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from baywright.clock import Clock, to_text
from baywright.db.connection import Database
from baywright.errors import StorageError
from baywright.version import __version__

MANIFEST_SUFFIX: Final[str] = ".json"
DATABASE_SUFFIX: Final[str] = ".sqlite3"
COUNTED_TABLES: Final[tuple[str, ...]] = (
    "audit_log",
    "warehouse",
    "setting",
    "item",
    "location",
    "partner",
    "lot",
    "receipt",
    "receipt_line",
    "stock_move",
    "outbound_order",
    "order_line",
    "storage_rate",
    "storage_charge",
    "cycle_count",
    "cycle_count_line",
)
HASH_CHUNK: Final[int] = 1 << 20


@dataclass(frozen=True, slots=True)
class Manifest:
    """What a backup file is, written beside it so a restore can check it."""

    database: str
    sha256: str
    bytes: int
    schema_version: int
    created_at: str
    tool_version: str
    counts: dict[str, int]

    def to_dict(self) -> dict[str, object]:
        return {
            "database": self.database,
            "sha256": self.sha256,
            "bytes": self.bytes,
            "schema_version": self.schema_version,
            "created_at": self.created_at,
            "tool_version": self.tool_version,
            "counts": self.counts,
        }

    @property
    def total_rows(self) -> int:
        """Every counted row in the backup."""
        return sum(self.counts.values())


def digest(path: Path) -> str:
    """The SHA-256 of a file, read in chunks so a large database does not sit in memory."""
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(HASH_CHUNK):
            hasher.update(chunk)
    return hasher.hexdigest()


def counts_of(database: Database) -> dict[str, int]:
    """The row count of every table a backup records."""
    read = database.read()
    counts: dict[str, int] = {}
    for table in COUNTED_TABLES:
        row = read.query_one(f"SELECT COUNT(*) AS total FROM {table}")  # noqa: S608
        counts[table] = 0 if row is None else int(row["total"])
    return counts


def schema_version_of(database: Database) -> int:
    """The newest migration the database has applied."""
    row = database.read().query_one(
        "SELECT COALESCE(MAX(version), 0) AS version FROM schema_migrations"
    )
    return 0 if row is None else int(row["version"])


def manifest_path(backup: Path) -> Path:
    """Where the manifest for this backup lives."""
    return backup.with_name(backup.name + MANIFEST_SUFFIX)


def create(
    database: Database, *, clock: Clock, directory: Path, name: str | None = None
) -> tuple[Path, Manifest]:
    """Write a consistent copy of the database and the manifest that describes it."""
    directory.mkdir(parents=True, exist_ok=True)
    stamp = to_text(clock.now()).replace(":", "").replace("-", "").split(".")[0]
    filename = f"{name or 'baywright'}-{stamp}{DATABASE_SUFFIX}"
    target = directory / filename
    if target.exists():
        raise StorageError("a backup with that name already exists", path=str(target))
    database.read().execute("VACUUM INTO ?", (str(target),))
    manifest = Manifest(
        database=target.name,
        sha256=digest(target),
        bytes=target.stat().st_size,
        schema_version=schema_version_of(database),
        created_at=to_text(clock.now()),
        tool_version=__version__,
        counts=counts_of(database),
    )
    manifest_path(target).write_text(
        json.dumps(manifest.to_dict(), indent=2) + "\n", encoding="utf-8"
    )
    return target, manifest


def read_manifest(backup: Path) -> Manifest:
    """Load the manifest beside a backup, refusing one that is missing or unreadable."""
    path = manifest_path(backup)
    if not path.exists():
        raise StorageError(
            "the backup has no manifest beside it", backup=str(backup), expected=str(path)
        )
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise StorageError("the manifest cannot be read", backup=str(backup)) from exc
    try:
        return Manifest(
            database=str(payload["database"]),
            sha256=str(payload["sha256"]),
            bytes=int(payload["bytes"]),
            schema_version=int(payload["schema_version"]),
            created_at=str(payload["created_at"]),
            tool_version=str(payload["tool_version"]),
            counts={str(key): int(value) for key, value in dict(payload["counts"]).items()},
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise StorageError("the manifest is incomplete", backup=str(backup)) from exc


@dataclass(frozen=True, slots=True)
class Verification:
    """What checking a backup found."""

    backup: Path
    manifest: Manifest
    matches: bool
    problems: tuple[str, ...]


def verify(backup: Path, *, newest_schema: int) -> Verification:
    """Check a backup against its manifest without touching the live database."""
    manifest = read_manifest(backup)
    problems: list[str] = []
    if not backup.exists():
        raise StorageError("the backup file is missing", backup=str(backup))
    if digest(backup) != manifest.sha256:
        problems.append("the file does not match the hash in its manifest")
    if backup.stat().st_size != manifest.bytes:
        problems.append("the file is not the size its manifest recorded")
    if manifest.schema_version > newest_schema:
        problems.append(
            f"the backup was taken by a newer schema ({manifest.schema_version}) "
            f"than this build ships ({newest_schema})"
        )
    if not problems:
        found = Database.open_read_only(backup)
        try:
            counts = counts_of(found)
        finally:
            found.close()
        for table, expected in manifest.counts.items():
            if counts.get(table) != expected:
                problems.append(
                    f"{table} holds {counts.get(table)} rows, the manifest recorded {expected}"
                )
    return Verification(
        backup=backup, manifest=manifest, matches=not problems, problems=tuple(problems)
    )


def restore(
    backup: Path, *, target: Path, newest_schema: int, clock: Clock
) -> tuple[Verification, Path | None]:
    """Replace the database with a verified backup, keeping the copy it replaced."""
    check = verify(backup, newest_schema=newest_schema)
    if not check.matches:
        return check, None
    target.parent.mkdir(parents=True, exist_ok=True)
    replaced: Path | None = None
    if target.exists():
        stamp = to_text(clock.now()).replace(":", "").replace("-", "").split(".")[0]
        replaced = target.with_name(f"{target.name}.replaced-{stamp}")
        target.replace(replaced)
    for suffix in ("-wal", "-shm"):
        sidecar = target.with_name(target.name + suffix)
        if sidecar.exists():
            sidecar.unlink()
    staging = target.with_name(target.name + ".restore-tmp")
    staging.write_bytes(backup.read_bytes())
    if digest(staging) != check.manifest.sha256:
        staging.unlink()
        raise StorageError("the copy made for the restore does not match the backup")
    staging.replace(target)
    return check, replaced


def describe(manifest: Manifest) -> str:
    """One sentence about a backup, for a report or a log line."""
    created = manifest.created_at
    return (
        f"{manifest.database}: {manifest.total_rows} rows, "
        f"schema {manifest.schema_version}, taken {created}"
    )
