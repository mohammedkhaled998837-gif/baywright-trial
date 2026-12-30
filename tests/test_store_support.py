"""The generic persistence helpers refuse what the allowlists do not name.

Every store builds a table name and a column list into a statement, which is safe
only because the names come from a closed list rather than from a caller. These
tests are about that boundary: a table nobody may write, a column nobody may set,
a uniqueness rule that was never declared, and a lookup that is not unique. Each
one is a refusal, and a refusal nobody tested is a refusal that can quietly turn
into a statement.
"""

from __future__ import annotations

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.errors import ConflictError, NotFoundError, UnsupportedError
from baywright.ids import CounterIdFactory
from baywright.spec.base import validate_spec
from baywright.spec.item import ItemSpec
from baywright.store import items as item_store
from baywright.store import locations as location_store
from baywright.store import support
from baywright.store.records import CodeStore


def an_item(database: Database, clock: FixedClock, ids: CounterIdFactory) -> str:
    """One stored item, and its identifier."""
    spec = validate_spec(ItemSpec, sku="MILK-1", name="Milk 1L")
    with database.transaction() as tx:
        return item_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec).id


def test_a_table_outside_the_allowlist_cannot_be_read_or_written(
    database: Database,
) -> None:
    """A table name a caller invents never reaches a statement."""
    with database.transaction() as tx, pytest.raises(UnsupportedError, match="not writable"):
        support.insert_record(tx, table="sqlite_master", values={"name": "x"})
    with database.transaction() as tx, pytest.raises(UnsupportedError, match="not readable"):
        support.fetch_one(tx, table="sqlite_master", identifier="x")


def test_a_column_outside_the_allowlist_cannot_be_written(database: Database) -> None:
    """The column list is closed too, not just the table name."""
    with database.transaction() as tx, pytest.raises(UnsupportedError, match="not writable"):
        support.insert_record(tx, table="item", values={"sku": "X-1", "surprise": "yes"})


def test_a_column_that_may_not_change_cannot_be_updated(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """A record's identity is not an editable field."""
    item_id = an_item(database, clock, ids)
    with database.transaction() as tx, pytest.raises(UnsupportedError, match="cannot be updated"):
        support.update_record(tx, table="item", identifier=item_id, values={"sku": "X-2"})
    with database.transaction() as tx, pytest.raises(UnsupportedError, match="cannot be updated"):
        support.set_column(
            tx,
            table="item",
            identifier=item_id,
            column="id",
            value="x",
            updated_at="2026-01-01T00:00:00+00:00",
        )


def test_a_uniqueness_rule_has_to_be_declared(database: Database) -> None:
    """`require_unique` checks a rule the schema declares, not one it assumes."""
    with database.transaction() as tx, pytest.raises(UnsupportedError, match="not defined"):
        support.require_unique(tx, table="item", column="name", value="Milk", field="name")


def test_a_lookup_that_is_not_unique_is_refused(database: Database) -> None:
    """Reading one row by a column that may repeat would pick one at random."""
    with database.transaction() as tx, pytest.raises(UnsupportedError, match="not defined"):
        support.fetch_by_column(tx, table="item", column="name", value="Milk")


def test_a_duplicate_value_is_refused_with_the_field_it_belongs_to(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """The message names the field an operator typed, not the constraint's name."""
    an_item(database, clock, ids)
    with database.transaction() as tx, pytest.raises(ConflictError, match="already in use"):
        support.require_unique(tx, table="item", column="sku", value="MILK-1", field="sku")


def test_a_row_that_is_not_there_is_a_typed_not_found(database: Database) -> None:
    """A missing row is an answer, not an exception from the driver."""
    with database.transaction() as tx:
        assert support.fetch_one(tx, table="item", identifier="nope") is None
    with database.transaction() as tx, pytest.raises(NotFoundError, match="item"):
        support.require_row(tx, table="item", identifier="nope", entity="item")


def test_a_generic_store_refuses_a_table_outside_the_allowlist() -> None:
    """The shared store is built from a table name, so it checks that name first."""
    with pytest.raises(UnsupportedError, match="not readable here"):
        CodeStore(table="sqlite_master", entity="x", mapper=location_store._to_location)


def test_a_filter_on_a_column_the_table_lacks_is_refused(database: Database) -> None:
    """A column named by a caller never reaches a statement, not even in a filter."""
    with database.transaction() as tx, pytest.raises(UnsupportedError, match="not readable"):
        location_store._RECORDS.page(tx, filters=(("surprise", "x"),), order_by="code", limit=5)
