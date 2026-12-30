"""The connection wrapper and its transaction boundary."""

from __future__ import annotations

import os
import sqlite3
import stat
from pathlib import Path

import pytest

from baywright.db.connection import Database, Transaction
from baywright.errors import StorageError
from tests.conftest import SETTING_INSERT, insert_setting


def test_opening_a_missing_database_is_refused(tmp_path: Path) -> None:
    with pytest.raises(StorageError) as caught:
        Database.open(tmp_path / "absent.sqlite3")
    assert caught.value.details["hint"] == "run 'bay init' to create it"


def test_creating_a_database_sets_owner_only_permissions(tmp_path: Path) -> None:
    path = tmp_path / "fresh.sqlite3"
    with Database.open(path, create=True):
        pass
    if os.name != "nt":  # Windows has no owner-only mode bits
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_foreign_keys_are_enforced(database: Database) -> None:
    with database.transaction() as tx:
        tx.execute("CREATE TABLE parent (id TEXT PRIMARY KEY)")
        tx.execute("CREATE TABLE child (id TEXT PRIMARY KEY, parent_id TEXT REFERENCES parent(id))")
    with pytest.raises(StorageError), database.transaction() as tx:
        tx.execute("INSERT INTO child (id, parent_id) VALUES ('c1', 'missing')")


def test_a_committed_transaction_persists(database: Database) -> None:
    with database.transaction() as tx:
        insert_setting(tx, "colour", "blue")
    row = database.read().query_one("SELECT value FROM setting WHERE key = 'colour'")
    assert row is not None
    assert row["value"] == "blue"


def _insert_then_fail(tx: Transaction) -> None:
    insert_setting(tx, "colour", "red")
    raise RuntimeError("something went wrong after the write")


def test_a_failed_transaction_rolls_back(database: Database) -> None:
    with pytest.raises(RuntimeError), database.transaction() as tx:
        _insert_then_fail(tx)
    assert database.read().count("SELECT count(*) FROM setting WHERE key = 'colour'") == 0


def test_a_nested_transaction_joins_the_outer_one(database: Database) -> None:
    with database.transaction() as outer:
        insert_setting(outer, "a", "1")
        with database.transaction() as inner:
            assert inner is outer
            insert_setting(inner, "b", "2")
        assert database.in_transaction
    assert database.read().count("SELECT count(*) FROM setting") == 2


def _nested_insert_then_fail(database: Database, outer: Transaction) -> None:
    insert_setting(outer, "a", "1")
    with database.transaction() as inner:
        insert_setting(inner, "b", "2")
        raise RuntimeError("inner failure")


def test_a_nested_failure_rolls_back_the_whole_scope(database: Database) -> None:
    with pytest.raises(RuntimeError), database.transaction() as outer:
        _nested_insert_then_fail(database, outer)
    assert database.read().count("SELECT count(*) FROM setting") == 0


def test_in_transaction_is_false_outside_a_scope(database: Database) -> None:
    assert not database.in_transaction


def test_a_duplicate_key_is_reported_as_a_storage_error(database: Database) -> None:
    with database.transaction() as tx:
        insert_setting(tx, "k")
    with pytest.raises(StorageError) as caught, database.transaction() as tx:
        insert_setting(tx, "k")
    assert caught.value.code == "storage"
    assert "UNIQUE" in str(caught.value.details["reason"])


def test_a_statement_sqlite_cannot_parse_is_reported_as_a_storage_error(
    database: Database,
) -> None:
    with pytest.raises(StorageError) as caught, database.transaction() as tx:
        tx.execute("SELECT * FROM table_that_does_not_exist")
    assert "no such table" in str(caught.value.details["reason"])


def test_a_statement_with_the_wrong_number_of_parameters_is_a_storage_error(
    database: Database,
) -> None:
    with pytest.raises(StorageError) as caught, database.transaction() as tx:
        tx.execute(SETTING_INSERT)
    assert "bindings" in str(caught.value.details["reason"])


def test_executemany_with_no_rows_writes_nothing(database: Database) -> None:
    with database.transaction() as tx:
        assert tx.executemany(SETTING_INSERT, []) == 0
    assert database.read().count("SELECT count(*) FROM setting") == 0


def test_count_returns_zero_when_nothing_matches(database: Database) -> None:
    assert database.read().count("SELECT count(*) FROM setting WHERE key = 'nothing'") == 0


def test_query_all_in_binds_one_json_parameter(database: Database) -> None:
    with database.transaction() as tx:
        for key in ("a", "b", "c"):
            tx.execute(
                "INSERT INTO setting (key, value, updated_at) VALUES (?, 'v', 'now')", (key,)
            )
    rows = database.read().query_all_in(
        "SELECT key FROM setting WHERE key IN (SELECT value FROM json_each(?)) ORDER BY key",
        ["a", "c"],
    )
    assert [row["key"] for row in rows] == ["a", "c"]


def test_require_schema_refuses_an_older_database(database: Database) -> None:
    database.require_schema(1)
    with pytest.raises(StorageError) as caught:
        database.require_schema(99)
    assert caught.value.details["hint"] == "run 'bay migrate'"


def test_is_writable_takes_and_releases_the_write_lock(database: Database) -> None:
    assert database.is_writable()
    assert not database.in_transaction


def test_executemany_writes_many_rows(database: Database) -> None:
    with database.transaction() as tx:
        written = tx.executemany(SETTING_INSERT, [("x", "1"), ("y", "2")])
    assert written == 2
    assert database.read().count("SELECT count(*) FROM setting") == 2


def test_the_row_factory_is_named_access(database: Database) -> None:
    row = database.read().query_one("SELECT 1 AS one")
    assert row is not None
    assert isinstance(row, sqlite3.Row)
    assert row["one"] == 1
