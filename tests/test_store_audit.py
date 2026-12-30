"""The audit trail: every entry attributable, readable per record and per actor."""

from __future__ import annotations

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.errors import InvariantError
from baywright.ids import CounterIdFactory
from baywright.store import audit


def test_an_entry_needs_a_non_blank_actor(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    with pytest.raises(InvariantError), database.transaction() as tx:
        audit.record(
            tx,
            ids=ids,
            clock=clock,
            actor="   ",
            action="item.create",
            entity="item",
            entity_id="itm_1",
        )


def test_an_entry_needs_an_action(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    with pytest.raises(InvariantError), database.transaction() as tx:
        audit.record(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            action="  ",
            entity="item",
            entity_id="itm_1",
        )


def test_entries_are_readable_per_record(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    with database.transaction() as tx:
        first = audit.record(
            tx,
            ids=ids,
            clock=clock,
            action="item.create",
            actor="tester",
            entity="item",
            entity_id="itm_1",
            detail={"sku": "BOLT"},
        )
        clock.advance(minutes=1)
        second = audit.record(
            tx,
            ids=ids,
            clock=clock,
            action="item.rename",
            actor="tester",
            entity="item",
            entity_id="itm_1",
        )
    assert first != second
    history = audit.for_entity(database.read(), entity="item", entity_id="itm_1")
    assert [entry["action"] for entry in history] == ["item.rename", "item.create"]
    assert history[1]["detail"] == {"sku": "BOLT"}
    assert history[0]["detail"] == {}


def test_recent_entries_can_be_filtered_by_actor(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    with database.transaction() as tx:
        for actor, entity_id in (("alice", "a1"), ("bob", "b1"), ("alice", "a2")):
            audit.record(
                tx,
                ids=ids,
                clock=clock,
                action="item.create",
                actor=actor,
                entity="item",
                entity_id=entity_id,
            )
    everything = audit.recent(database.read())
    assert len(everything) == 3
    alice_only = audit.recent(database.read(), actor="alice")
    assert [entry["entity_id"] for entry in alice_only] == ["a2", "a1"]


def test_the_limit_is_honoured(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    with database.transaction() as tx:
        for index in range(5):
            audit.record(
                tx,
                ids=ids,
                clock=clock,
                action="item.create",
                actor="tester",
                entity="item",
                entity_id=f"itm_{index}",
            )
    assert len(audit.recent(database.read(), limit=2)) == 2


def test_latest_instant_is_none_on_an_empty_log(database: Database) -> None:
    assert audit.latest_instant(database.read()) is None


def test_latest_instant_reports_the_newest_entry(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    with database.transaction() as tx:
        audit.record(
            tx,
            ids=ids,
            clock=clock,
            action="item.create",
            actor="tester",
            entity="item",
            entity_id="itm_1",
        )
        clock.advance(hours=2)
        audit.record(
            tx,
            ids=ids,
            clock=clock,
            action="item.create",
            actor="tester",
            entity="item",
            entity_id="itm_2",
        )
    latest = audit.latest_instant(database.read())
    assert latest is not None
    assert latest.startswith("2026-03-01T11:00:00")


def test_a_request_identifier_is_stored_when_given(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    with database.transaction() as tx:
        audit.record(
            tx,
            ids=ids,
            clock=clock,
            action="item.create",
            actor="tester",
            entity="item",
            entity_id="itm_1",
            request_id="req-9",
        )
    history = audit.for_entity(database.read(), entity="item", entity_id="itm_1")
    assert history[0]["request_id"] == "req-9"
