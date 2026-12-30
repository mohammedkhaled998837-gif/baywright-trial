"""Cycle counts: the snapshot, the recorded quantities, and the corrections posted."""

from __future__ import annotations

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.errors import ConflictError, NotFoundError
from baywright.ids import CounterIdFactory
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.count import CountSpec
from baywright.spec.enums import CountStatus, MoveKind
from baywright.store import counting, stock
from tests.test_store_allocation import make_item, make_location, make_lot, stock_at


def open_count(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    location_id: str,
    number: str = "CNT-1",
) -> counting.CycleCount:
    spec = validate_spec(CountSpec, number=number, location_id=location_id)
    with database.transaction() as tx:
        return counting.open_count(tx, ids=ids, clock=clock, actor="tester", spec=spec)


def record(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    count_id: str,
    *,
    counted: str,
    sku: str = "MILK-1",
    lot_code: str | None = "L-1",
) -> counting.CycleCountLine:
    with database.transaction() as tx:
        return counting.record(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            count_id=count_id,
            item_sku=sku,
            lot_code=lot_code,
            counted_milli=Quantity.parse(counted).milli,
        )


def post(
    database: Database, clock: FixedClock, ids: CounterIdFactory, count_id: str
) -> counting.CycleCount:
    with database.transaction() as tx:
        return counting.post(tx, ids=ids, clock=clock, actor="tester", count_id=count_id)


def shelved(database: Database, clock: FixedClock, ids: CounterIdFactory) -> tuple[str, str, str]:
    """An item, its lot and a location holding ten of it."""
    item = make_item(database, clock, ids)
    place = make_location(database, clock, ids, code="A-01-01")
    lot = make_lot(database, clock, ids, item, code="L-1", received_days_ago=1, expires_in_days=60)
    stock_at(database, clock, ids, item_id=item, lot_id=lot, location_id=place, quantity="10")
    return item, lot, place


def test_opening_a_count_snapshots_what_the_ledger_says(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    _, lot, place = shelved(database, clock, ids)
    count = open_count(database, clock, ids, place)
    with database.transaction() as tx:
        lines = counting.lines_of(tx, count.id)
    assert len(lines) == 1
    assert lines[0].lot_id == lot
    assert lines[0].expected_milli == 10_000
    assert lines[0].counted_milli is None
    assert lines[0].variance_milli is None
    assert not lines[0].is_counted


def test_recording_a_quantity_sets_the_variance(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    _, _, place = shelved(database, clock, ids)
    count = open_count(database, clock, ids, place)
    line = record(database, clock, ids, count.id, counted="9")
    assert line.counted_milli == 9000
    assert line.variance_milli == -1000
    assert line.is_counted


def test_posting_refuses_while_a_line_is_uncounted(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, _, place = shelved(database, clock, ids)
    other = make_lot(
        database, clock, ids, item, code="L-2", received_days_ago=1, expires_in_days=60
    )
    stock_at(database, clock, ids, item_id=item, lot_id=other, location_id=place, quantity="5")
    count = open_count(database, clock, ids, place)
    record(database, clock, ids, count.id, counted="10")
    with database.transaction() as tx, pytest.raises(ConflictError) as caught:
        counting.post(tx, ids=ids, clock=clock, actor="tester", count_id=count.id)
    assert caught.value.details["uncounted"] == [2]


def test_posting_writes_one_correction_per_difference(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, lot, place = shelved(database, clock, ids)
    count = open_count(database, clock, ids, place)
    record(database, clock, ids, count.id, counted="9")
    posted = post(database, clock, ids, count.id)
    assert posted.status is CountStatus.POSTED
    with database.transaction() as tx:
        moves = stock.moves_for(tx, reference_type="cycle_count", reference_id=count.id)
        held = stock.quantity_of(tx, item_id=item, lot_id=lot, location_id=place)
    assert len(moves) == 1
    assert moves[0].kind is MoveKind.COUNT_CORRECTION
    assert moves[0].quantity.milli == -1000
    assert held.milli == 9000


def test_a_matching_line_writes_no_correction(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    _, _, place = shelved(database, clock, ids)
    count = open_count(database, clock, ids, place)
    record(database, clock, ids, count.id, counted="10")
    post(database, clock, ids, count.id)
    with database.transaction() as tx:
        moves = stock.moves_for(tx, reference_type="cycle_count", reference_id=count.id)
    assert moves == []


def test_a_posted_count_cannot_be_posted_again(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    _, _, place = shelved(database, clock, ids)
    count = open_count(database, clock, ids, place)
    record(database, clock, ids, count.id, counted="9")
    post(database, clock, ids, count.id)
    with pytest.raises(ConflictError):
        post(database, clock, ids, count.id)


def test_a_cancelled_count_cannot_be_posted(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    _, _, place = shelved(database, clock, ids)
    count = open_count(database, clock, ids, place)
    record(database, clock, ids, count.id, counted="9")
    with database.transaction() as tx:
        counting.cancel(tx, ids=ids, clock=clock, actor="tester", count_id=count.id)
    with pytest.raises(ConflictError):
        post(database, clock, ids, count.id)


def test_a_location_that_held_nothing_opens_an_empty_count_that_cannot_post(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    place = make_location(database, clock, ids, code="A-01-02")
    count = open_count(database, clock, ids, place)
    with database.transaction() as tx:
        assert counting.lines_of(tx, count.id) == []
    with pytest.raises(ConflictError):
        post(database, clock, ids, count.id)


def test_recording_an_item_the_count_does_not_carry_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    _, _, place = shelved(database, clock, ids)
    count = open_count(database, clock, ids, place)
    with pytest.raises(NotFoundError):
        record(database, clock, ids, count.id, sku="BREAD-1", counted="1")
