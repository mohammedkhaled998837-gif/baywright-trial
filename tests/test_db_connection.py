"""The connection: the transaction boundary, the read-only copy, and the lock probe.

Everything in this program writes through `Database.transaction()`, which is why
the interesting cases are the ones that are not the happy path: a second
transaction nested inside the first, a rollback that must not leave the connection
half-open, a copy opened without being rewritten, and the probe that tells a health
check whether this process can take the write lock at all.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database, Transaction
from baywright.db.migrations import apply_migrations
from baywright.db.schema import MIGRATIONS
from baywright.errors import StorageError


def a_database(tmp_path: Path, clock: FixedClock) -> Database:
    database = Database.open(tmp_path / "baywright.sqlite3", create=True)
    apply_migrations(database, clock=clock, migrations=MIGRATIONS)
    return database


def test_a_missing_file_cannot_be_opened_read_only(tmp_path: Path) -> None:
    """A copy that is not there is a typed error, and it says what to run."""
    with pytest.raises(StorageError, match="does not exist") as raised:
        Database.open_read_only(tmp_path / "nothing.sqlite3")
    assert "bay init" in str(raised.value.details.get("hint"))


def test_a_read_only_copy_is_not_rewritten(tmp_path: Path, clock: FixedClock) -> None:
    """Opening a copy for inspection must not change its bytes."""
    database = a_database(tmp_path, clock)
    database.close()
    path = tmp_path / "baywright.sqlite3"
    before = path.read_bytes()
    copy = Database.open_read_only(path)
    try:
        assert copy.read().query_one("SELECT count(*) FROM item") is not None
    finally:
        copy.close()
    assert path.read_bytes() == before


def test_a_nested_transaction_joins_the_outer_one(tmp_path: Path, clock: FixedClock) -> None:
    """A store that opens a transaction inside another does not commit early."""
    database = a_database(tmp_path, clock)
    with database.transaction() as outer, database.transaction() as inner:
        assert inner is outer
        outer.execute("INSERT INTO setting (key, value, updated_at) VALUES ('a', '1', 'now')")
    assert database.read().count("SELECT count(*) FROM setting") == 1


def test_a_failed_transaction_leaves_nothing_behind(tmp_path: Path, clock: FixedClock) -> None:
    """A rollback is a rollback: the connection stays usable afterwards."""
    database = a_database(tmp_path, clock)

    def failing(tx: Transaction) -> None:
        tx.execute("INSERT INTO setting (key, value, updated_at) VALUES ('b', '1', 'now')")
        raise RuntimeError("the work failed")

    with pytest.raises(RuntimeError), database.transaction() as tx:
        failing(tx)
    assert database.read().count("SELECT count(*) FROM setting") == 0
    with database.transaction() as tx:
        tx.execute("INSERT INTO setting (key, value, updated_at) VALUES ('c', '1', 'now')")
    assert database.read().count("SELECT count(*) FROM setting") == 1


def test_the_write_probe_is_false_while_another_connection_holds_the_lock(
    tmp_path: Path, clock: FixedClock
) -> None:
    """The health check asks a real question: can this process write right now."""
    database = a_database(tmp_path, clock)
    assert database.is_writable()
    other = sqlite3.connect(str(tmp_path / "baywright.sqlite3"))
    other.isolation_level = None
    other.execute("BEGIN IMMEDIATE")
    try:
        assert not database.is_writable()
    finally:
        other.execute("ROLLBACK")
        other.close()
    assert database.is_writable()


def test_a_count_of_nothing_is_zero(tmp_path: Path, clock: FixedClock) -> None:
    """A query that matches no row counts zero rather than failing."""
    database = a_database(tmp_path, clock)
    assert database.read().count("SELECT id FROM item WHERE sku = 'NOPE'") == 0


def test_an_in_list_is_bound_as_one_parameter(tmp_path: Path, clock: FixedClock) -> None:
    """The IN-list helper binds the list as JSON, so no statement is built from values."""
    database = a_database(tmp_path, clock)
    with database.transaction() as tx:
        tx.execute("INSERT INTO setting (key, value, updated_at) VALUES ('x', '1', 'now')")
        tx.execute("INSERT INTO setting (key, value, updated_at) VALUES ('y', '1', 'now')")
    rows = database.read().query_all_in(
        "SELECT key FROM setting WHERE key IN (SELECT value FROM json_each(?)) ORDER BY key",
        ["x", "y"],
    )
    assert [str(row["key"]) for row in rows] == ["x", "y"]


def test_a_new_database_is_readable_only_by_its_owner(tmp_path: Path, clock: FixedClock) -> None:
    """The warehouse file is one customer's business, so nobody else may read it.

    The mode is set on creation only: a file that already exists is left as its
    owner made it, which is why this checks a fresh path rather than a reopened one.
    """
    path = tmp_path / "fresh" / "baywright.sqlite3"
    database = Database.open(path, create=True)
    try:
        assert path.exists()
        mode = path.stat().st_mode & 0o777
        if os.name != "nt":  # Windows has no owner-only mode bits
            assert mode == 0o600, oct(mode)
    finally:
        database.close()


@pytest.mark.skipif(os.name == "nt", reason="Windows has no owner-only mode bits")
def test_an_existing_database_keeps_the_mode_its_owner_gave_it(
    tmp_path: Path, clock: FixedClock
) -> None:
    """Reopening a warehouse must not quietly tighten or loosen what is there."""
    path = tmp_path / "shared.sqlite3"
    first = Database.open(path, create=True)
    first.close()
    path.chmod(0o640)
    again = Database.open(path, create=True)
    try:
        assert path.stat().st_mode & 0o777 == 0o640
    finally:
        again.close()
