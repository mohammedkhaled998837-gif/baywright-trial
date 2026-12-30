"""The warehouse record: one per database, audited on creation."""

from __future__ import annotations

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.errors import ConflictError, InputError, InvariantError
from baywright.ids import CounterIdFactory
from baywright.store import audit, warehouse


def _create(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    *,
    code: str = "MAIN",
    name: str = "Main Warehouse",
    timezone_offset_hours: int = 0,
) -> warehouse.Warehouse:
    with database.transaction() as tx:
        return warehouse.create(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            code=code,
            name=name,
            timezone_offset_hours=timezone_offset_hours,
        )


def test_get_returns_none_before_the_warehouse_exists(database: Database) -> None:
    assert warehouse.get(database.read()) is None


def test_create_records_the_facility(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    created = _create(
        database, clock, ids, code="dc-2", name="  Riverside  ", timezone_offset_hours=2
    )
    assert created.code == "DC-2"
    assert created.name == "Riverside"
    assert created.timezone_offset_hours == 2
    assert created.created_at == created.updated_at
    assert warehouse.get(database.read()) == created


def test_create_writes_one_audit_row(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    created = _create(database, clock, ids)
    history = audit.for_entity(database.read(), entity="warehouse", entity_id=created.id)
    assert len(history) == 1
    assert history[0]["action"] == "warehouse.create"
    assert history[0]["actor"] == "tester"
    assert history[0]["detail"] == {"code": "MAIN", "name": "Main Warehouse"}


def test_a_second_warehouse_is_a_conflict(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    _create(database, clock, ids)
    with pytest.raises(ConflictError):
        _create(database, clock, ids, code="OTHER")


@pytest.mark.parametrize("code", ["", "lower case", "way-too-long-code-value", "MAIN_1", "MAIN.1"])
def test_an_invalid_code_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory, code: str
) -> None:
    with pytest.raises(InputError):
        _create(database, clock, ids, code=code)


def test_a_blank_name_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    with pytest.raises(InputError):
        _create(database, clock, ids, name="   ")


def test_a_name_that_is_too_long_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    with pytest.raises(InputError):
        _create(database, clock, ids, name="x" * 200)


def test_an_impossible_timezone_offset_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    with pytest.raises(InputError):
        _create(database, clock, ids, timezone_offset_hours=15)


def test_rename_keeps_the_code_and_audits_the_change(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    created = _create(database, clock, ids)
    clock.advance(hours=1)
    with database.transaction() as tx:
        renamed = warehouse.rename(tx, ids=ids, clock=clock, actor="supervisor", name="West Dock")
    assert renamed.code == created.code
    assert renamed.name == "West Dock"
    assert renamed.updated_at > renamed.created_at
    history = audit.for_entity(database.read(), entity="warehouse", entity_id=created.id)
    assert [entry["action"] for entry in history] == ["warehouse.rename", "warehouse.create"]
    assert history[0]["detail"] == {"from": "Main Warehouse", "to": "West Dock"}


def test_rename_without_a_warehouse_is_a_conflict(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    with pytest.raises(ConflictError), database.transaction() as tx:
        warehouse.rename(tx, ids=ids, clock=clock, actor="tester", name="Nowhere")


def test_create_requires_an_actor(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    with pytest.raises(InvariantError), database.transaction() as tx:
        warehouse.create(tx, ids=ids, clock=clock, actor="  ", code="MAIN", name="Main Warehouse")
