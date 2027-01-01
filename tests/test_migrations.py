"""The migration runner: append-only, contiguous, atomic."""

from __future__ import annotations

from pathlib import Path

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.db.migrations import Migration, applied_versions, apply_migrations, check_contiguous
from baywright.db.schema import MIGRATIONS
from baywright.errors import StorageError


def test_the_shipped_migrations_are_contiguous() -> None:
    check_contiguous(MIGRATIONS)
    shipped = [migration.version for migration in MIGRATIONS]
    assert shipped == list(range(1, len(MIGRATIONS) + 1))


def test_a_gap_in_the_versions_is_refused() -> None:
    with pytest.raises(StorageError) as caught:
        check_contiguous(
            [
                Migration(1, "first", ("CREATE TABLE a (id TEXT)",)),
                Migration(3, "third", ("CREATE TABLE c (id TEXT)",)),
            ]
        )
    assert caught.value.details["found"] == [1, 3]


def test_a_migration_needs_a_name_and_statements() -> None:
    with pytest.raises(StorageError):
        Migration(1, "  ", ("SELECT 1",))
    with pytest.raises(StorageError):
        Migration(1, "empty", ())
    with pytest.raises(StorageError):
        Migration(0, "zero", ("SELECT 1",))


def test_applying_migrations_records_each_version(tmp_path: Path, clock: FixedClock) -> None:
    db = Database.open(tmp_path / "db.sqlite3", create=True)
    try:
        applied = apply_migrations(db, clock=clock, migrations=MIGRATIONS)
        shipped = [migration.version for migration in MIGRATIONS]
        assert applied == shipped
        assert applied_versions(db) == shipped
        assert apply_migrations(db, clock=clock, migrations=MIGRATIONS) == []
    finally:
        db.close()


def test_a_failing_migration_leaves_the_database_unchanged(
    tmp_path: Path, clock: FixedClock
) -> None:
    db = Database.open(tmp_path / "db.sqlite3", create=True)
    broken = (
        Migration(1, "ok", ("CREATE TABLE kept (id TEXT)",)),
        Migration(2, "broken", ("CREATE TABLE half (id TEXT)", "THIS IS NOT SQL")),
    )
    try:
        with pytest.raises(StorageError):
            apply_migrations(db, clock=clock, migrations=broken)
        assert applied_versions(db) == [1]
        assert db.read().count("SELECT count(*) FROM sqlite_master WHERE name = 'half'") == 0
    finally:
        db.close()


def test_a_database_with_unknown_migrations_is_refused(tmp_path: Path, clock: FixedClock) -> None:
    db = Database.open(tmp_path / "db.sqlite3", create=True)
    try:
        apply_migrations(db, clock=clock, migrations=MIGRATIONS)
        db.connection.execute(
            "INSERT INTO schema_migrations (version, name, applied_at) VALUES (99, 'future', 'now')"
        )
        with pytest.raises(StorageError) as caught:
            apply_migrations(db, clock=clock, migrations=MIGRATIONS)
        assert caught.value.details["versions"] == [99]
    finally:
        db.close()


def test_the_core_schema_creates_the_expected_tables(database: Database) -> None:
    names = {
        row["name"]
        for row in database.read().query_all("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    assert {"audit_log", "warehouse", "setting", "schema_migrations"} <= names


def test_the_audit_table_requires_a_non_blank_actor(database: Database) -> None:
    with pytest.raises(StorageError), database.transaction() as tx:
        tx.execute(
            """
                INSERT INTO audit_log (id, occurred_at, actor, action, entity, entity_id)
                VALUES ('a1', 'now', '   ', 'create', 'item', 'i1')
                """
        )


def test_the_credit_note_table_arrives_at_version_thirteen(database: Database) -> None:
    """A credit beside the invoice, with a reason and a positive amount, or nothing."""
    versions = [
        row["version"]
        for row in database.read().query_all(
            "SELECT version FROM schema_migrations ORDER BY version"
        )
    ]
    assert 13 in versions
    names = {
        row["name"]
        for row in database.read().query_all("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    assert "invoice_credit" in names
    with pytest.raises(StorageError), database.transaction() as tx:
        tx.execute(
            """
            INSERT INTO invoice_credit
                (id, invoice_id, amount_cents, currency, reason, credited_at)
            VALUES ('c1', 'missing', 100, 'USD', '   ', 'now')
            """
        )


def test_the_write_off_table_arrives_at_version_fourteen(database: Database) -> None:
    """A loss is not a correction, so it gets its own table with its own reason."""
    versions = [
        row["version"]
        for row in database.read().query_all(
            "SELECT version FROM schema_migrations ORDER BY version"
        )
    ]
    assert 14 in versions
    names = {
        row["name"]
        for row in database.read().query_all("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    assert "invoice_writeoff" in names
    with pytest.raises(StorageError), database.transaction() as tx:
        tx.execute(
            """
            INSERT INTO invoice_writeoff
                (id, invoice_id, amount_cents, currency, reason, written_off_at)
            VALUES ('w1', 'missing', 100, 'USD', '  ', 'now')
            """
        )


def test_a_void_invoice_keeps_its_number_and_gains_two_columns(database: Database) -> None:
    """Marked, never edited: the customer may already hold a copy of the bill."""
    versions = [
        row["version"]
        for row in database.read().query_all(
            "SELECT version FROM schema_migrations ORDER BY version"
        )
    ]
    assert 15 in versions
    columns = {row["name"] for row in database.read().query_all("PRAGMA table_info(invoice)")}
    assert {"voided_at", "void_reason"} <= columns


def test_an_invoice_gains_the_customer_it_is_addressed_to(database: Database) -> None:
    """Nullable, because the bills already issued have no customer to invent."""
    versions = [
        row["version"]
        for row in database.read().query_all(
            "SELECT version FROM schema_migrations ORDER BY version"
        )
    ]
    assert 16 in versions
    columns = {row["name"] for row in database.read().query_all("PRAGMA table_info(invoice)")}
    assert "customer_id" in columns
    nullable = next(
        row
        for row in database.read().query_all("PRAGMA table_info(invoice)")
        if row["name"] == "customer_id"
    )
    assert nullable["notnull"] == 0


def test_a_dispute_is_two_nullable_columns_on_the_invoice(database: Database) -> None:
    """Not a credit and not a write-off: the balance stays, the chasing changes."""
    versions = [
        row["version"]
        for row in database.read().query_all(
            "SELECT version FROM schema_migrations ORDER BY version"
        )
    ]
    assert 17 in versions
    columns = {row["name"] for row in database.read().query_all("PRAGMA table_info(invoice)")}
    assert {"disputed_at", "dispute_reason"} <= columns


def test_a_reminder_is_its_own_dated_row(database: Database) -> None:
    """The invoice is issued once and never edited; a reminder happened afterwards."""
    versions = [
        row["version"]
        for row in database.read().query_all(
            "SELECT version FROM schema_migrations ORDER BY version"
        )
    ]
    assert 18 in versions
    names = {
        row["name"]
        for row in database.read().query_all("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    assert "invoice_reminder" in names


def test_terms_and_a_due_date_are_both_nullable(database: Database) -> None:
    """Nobody agreed a due date for the bills already issued, so none is invented."""
    versions = [
        row["version"]
        for row in database.read().query_all(
            "SELECT version FROM schema_migrations ORDER BY version"
        )
    ]
    assert versions[-5:] == [28, 29, 30, 31, 32]
    partner_columns = {
        row["name"] for row in database.read().query_all("PRAGMA table_info(partner)")
    }
    invoice_columns = {
        row["name"] for row in database.read().query_all("PRAGMA table_info(invoice)")
    }
    assert "payment_terms_days" in partner_columns
    assert "due_on" in invoice_columns


def test_a_partner_can_carry_a_credit_limit(database: Database) -> None:
    """Version 20 adds the column, and leaves it empty until somebody records a limit."""
    with database.transaction() as tx:
        columns = {str(row["name"]) for row in tx.query_all("PRAGMA table_info(partner)")}
    assert "credit_limit_cents" in columns


def test_a_partner_can_carry_a_credit_hold(database: Database) -> None:
    """Version 24 adds the hold and the reason, and leaves both empty until somebody acts."""
    with database.transaction() as tx:
        columns = {str(row["name"]) for row in tx.query_all("PRAGMA table_info(partner)")}
    assert "credit_hold_at" in columns
    assert "credit_hold_reason" in columns


def test_a_hold_can_carry_the_day_it_is_reviewed(database: Database) -> None:
    """Version 25 adds the review date, empty until somebody sets one."""
    with database.transaction() as tx:
        columns = {str(row["name"]) for row in tx.query_all("PRAGMA table_info(partner)")}
    assert "credit_hold_review_on" in columns


def test_a_lot_can_carry_the_reason_it_was_held(database: Database) -> None:
    """Version 26 adds the hold and its reason, empty until somebody takes a lot out."""
    with database.transaction() as tx:
        columns = {str(row["name"]) for row in tx.query_all("PRAGMA table_info(lot)")}
    assert "hold_at" in columns
    assert "hold_reason" in columns


def test_an_item_can_carry_the_level_it_is_reordered_at(database: Database) -> None:
    """Version 27 adds the reorder level, empty until somebody decides one."""
    with database.transaction() as tx:
        columns = {str(row["name"]) for row in tx.query_all("PRAGMA table_info(item)")}
    assert "reorder_point_milli" in columns


def test_a_partner_carries_a_telephone_number(database: Database) -> None:
    """The number is nullable: a partner nobody has rung yet is not a partner with a blank one."""
    columns = {row["name"]: row for row in database.read().query_all("PRAGMA table_info(partner)")}
    assert "phone" in columns
    assert not columns["phone"]["notnull"]
