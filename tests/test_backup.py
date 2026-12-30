"""Backups: the manifest, the check, and a restore that refuses a bad copy."""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

from baywright import backup
from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.db.schema import MIGRATIONS
from baywright.errors import StorageError
from baywright.ids import CounterIdFactory
from baywright.spec.base import validate_spec
from baywright.spec.item import ItemSpec
from baywright.store import items as item_store

NEWEST_SCHEMA = MIGRATIONS[-1].version


def add_item(database: Database, clock: FixedClock, ids: CounterIdFactory, *, sku: str) -> None:
    spec = validate_spec(ItemSpec, sku=sku, name=f"Item {sku}")
    with database.transaction() as tx:
        item_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec)


def test_a_backup_records_the_hash_the_size_and_the_counts(
    database: Database, clock: FixedClock, ids: CounterIdFactory, tmp_path: Path
) -> None:
    add_item(database, clock, ids, sku="MILK-1")
    target, manifest = backup.create(database, clock=clock, directory=tmp_path / "backups")
    assert target.exists()
    assert manifest.counts["item"] == 1
    assert manifest.bytes == target.stat().st_size
    assert manifest.sha256 == backup.digest(target)
    assert manifest.schema_version == NEWEST_SCHEMA
    assert backup.manifest_path(target).exists()


def test_verify_accepts_an_intact_backup(
    database: Database, clock: FixedClock, ids: CounterIdFactory, tmp_path: Path
) -> None:
    add_item(database, clock, ids, sku="MILK-1")
    target, _ = backup.create(database, clock=clock, directory=tmp_path)
    check = backup.verify(target, newest_schema=NEWEST_SCHEMA)
    assert check.matches
    assert check.problems == ()


def test_verify_refuses_a_file_whose_bytes_changed(
    database: Database, clock: FixedClock, ids: CounterIdFactory, tmp_path: Path
) -> None:
    add_item(database, clock, ids, sku="MILK-1")
    target, _ = backup.create(database, clock=clock, directory=tmp_path)
    target.write_bytes(target.read_bytes() + b"x")
    check = backup.verify(target, newest_schema=NEWEST_SCHEMA)
    assert not check.matches
    assert any("hash" in problem for problem in check.problems)


def test_verify_refuses_a_backup_from_a_newer_schema(
    database: Database, clock: FixedClock, ids: CounterIdFactory, tmp_path: Path
) -> None:
    add_item(database, clock, ids, sku="MILK-1")
    target, _ = backup.create(database, clock=clock, directory=tmp_path)
    check = backup.verify(target, newest_schema=NEWEST_SCHEMA - 1)
    assert not check.matches
    assert any("newer schema" in problem for problem in check.problems)


def test_a_backup_without_a_manifest_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory, tmp_path: Path
) -> None:
    target, _ = backup.create(database, clock=clock, directory=tmp_path)
    backup.manifest_path(target).unlink()
    with pytest.raises(StorageError):
        backup.verify(target, newest_schema=NEWEST_SCHEMA)


def test_restore_puts_the_older_state_back_and_keeps_the_copy_it_replaced(
    database: Database, clock: FixedClock, ids: CounterIdFactory, tmp_path: Path
) -> None:
    add_item(database, clock, ids, sku="MILK-1")
    target, manifest = backup.create(database, clock=clock, directory=tmp_path / "backups")
    add_item(database, clock, ids, sku="BREAD-1")
    live = database.path
    database.close()
    check, replaced = backup.restore(target, target=live, newest_schema=NEWEST_SCHEMA, clock=clock)
    assert check.matches
    assert replaced is not None
    assert replaced.exists()
    restored = Database.open(live, create=False)
    try:
        counts = backup.counts_of(restored)
    finally:
        restored.close()
    assert counts["item"] == manifest.counts["item"] == 1


def test_restore_leaves_the_database_alone_when_the_copy_is_bad(
    database: Database, clock: FixedClock, ids: CounterIdFactory, tmp_path: Path
) -> None:
    add_item(database, clock, ids, sku="MILK-1")
    target, _ = backup.create(database, clock=clock, directory=tmp_path)
    target.write_bytes(target.read_bytes() + b"x")
    live = database.path
    check, replaced = backup.restore(target, target=live, newest_schema=NEWEST_SCHEMA, clock=clock)
    assert not check.matches
    assert replaced is None
    with database.transaction() as tx:
        assert item_store.find_by_sku(tx, "MILK-1") is not None


def test_a_backup_that_already_exists_is_not_overwritten(
    database: Database, clock: FixedClock, tmp_path: Path
) -> None:
    """A second backup with the same name would hide the first one's bytes."""
    backup.create(database, clock=clock, directory=tmp_path / "b")
    with pytest.raises(StorageError, match="already exists"):
        backup.create(database, clock=clock, directory=tmp_path / "b")


def test_a_manifest_that_is_not_json_is_refused(
    database: Database, clock: FixedClock, tmp_path: Path
) -> None:
    """A manifest is read by the restore, so an unreadable one stops it there."""
    target, _ = backup.create(database, clock=clock, directory=tmp_path / "b")
    backup.manifest_path(target).write_text("not json", encoding="utf-8")
    with pytest.raises(StorageError, match="cannot be read"):
        backup.verify(target, newest_schema=NEWEST_SCHEMA)


def test_a_manifest_missing_a_field_is_refused(
    database: Database, clock: FixedClock, tmp_path: Path
) -> None:
    """A manifest with no hash cannot prove anything, so it is refused as incomplete."""
    target, _ = backup.create(database, clock=clock, directory=tmp_path / "b")
    backup.manifest_path(target).write_text('{"database": "x"}', encoding="utf-8")
    with pytest.raises(StorageError, match="incomplete"):
        backup.verify(target, newest_schema=NEWEST_SCHEMA)


def test_a_table_whose_count_changed_is_reported(
    database: Database, clock: FixedClock, ids: CounterIdFactory, tmp_path: Path
) -> None:
    """The counts are what catch a copy that was edited rather than truncated."""
    add_item(database, clock, ids, sku="MILK-1")
    target, manifest = backup.create(database, clock=clock, directory=tmp_path / "b")
    wrong = manifest.__class__(
        database=manifest.database,
        sha256=backup.digest(target),
        bytes=target.stat().st_size,
        schema_version=manifest.schema_version,
        created_at=manifest.created_at,
        tool_version=manifest.tool_version,
        counts={**manifest.counts, "item": 99},
    )
    backup.manifest_path(target).write_text(
        json.dumps(dataclasses.asdict(wrong), default=str), encoding="utf-8"
    )
    result = backup.verify(target, newest_schema=NEWEST_SCHEMA)
    assert not result.matches
    assert any("item holds" in problem for problem in result.problems)


def test_the_backup_file_must_still_be_there(
    database: Database, clock: FixedClock, tmp_path: Path
) -> None:
    """A manifest without its database is not a backup."""
    target, _ = backup.create(database, clock=clock, directory=tmp_path / "b")
    target.unlink()
    with pytest.raises(StorageError, match="missing"):
        backup.verify(target, newest_schema=NEWEST_SCHEMA)
