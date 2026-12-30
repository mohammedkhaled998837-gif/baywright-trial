"""Putaway: which location takes a quantity, and what refuses one."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.errors import ConflictError
from baywright.ids import CounterIdFactory
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.enums import MoveKind
from baywright.spec.item import ItemSpec
from baywright.spec.location import LocationSpec
from baywright.spec.lot import LotSpec
from baywright.store import items as item_store
from baywright.store import locations as location_store
from baywright.store import lots as lot_store
from baywright.store import putaway, stock


def make_item(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    *,
    sku: str = "MILK-1",
    storage: str = "ambient",
) -> item_store.Item:
    spec = validate_spec(ItemSpec, sku=sku, name=sku, storage_requirement=storage)
    with database.transaction() as tx:
        return item_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec)


def make_location(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    *,
    code: str,
    capacity: str = "100",
    **overrides: object,
) -> location_store.Location:
    values: dict[str, object] = {
        "code": code,
        "aisle": 1,
        "bay": 1,
        "level": 1,
        "capacity": Quantity.parse(capacity),
    }
    values.update(overrides)
    spec = validate_spec(LocationSpec, **values)
    with database.transaction() as tx:
        return location_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec)


def receive(
    database: Database, clock: FixedClock, ids: CounterIdFactory, item_id: str, quantity: str
) -> None:
    """Leave stock on the dock, the way a posted receipt does."""
    with database.transaction() as tx:
        stock.record(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            request=stock.MoveRequest(
                kind=MoveKind.RECEIPT,
                item_id=item_id,
                quantity=Quantity.parse(quantity),
                reference_type="receipt",
                reference_id="rcp_1",
            ),
        )


def put_away(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    item_id: str,
    quantity: str,
    *,
    location_id: str | None = None,
) -> stock.StockMove:
    with database.transaction() as tx:
        return putaway.place(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            item_id=item_id,
            quantity=Quantity.parse(quantity),
            location_id=location_id,
        )


def test_an_empty_location_takes_the_quantity(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    place = make_location(database, clock, ids, code="A-01-01")
    receive(database, clock, ids, item.id, "10")
    move = put_away(database, clock, ids, item.id, "10")
    assert move.location_id == place.id
    with database.transaction() as tx:
        placed = stock.quantity_of(tx, item_id=item.id, location_id=place.id)
    assert placed.milli == 10000


def test_capacity_comes_from_the_ledger_not_a_column(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    make_location(database, clock, ids, code="A-01-01", capacity="5")
    big = make_location(database, clock, ids, code="B-01-01", capacity="50")
    receive(database, clock, ids, item.id, "10")
    with database.transaction() as tx:
        ranked = putaway.candidates(tx, item_id=item.id, quantity=Quantity.parse("10"))
    assert [candidate.location.id for candidate in ranked] == [big.id]


def test_a_full_location_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    make_location(database, clock, ids, code="A-01-01", capacity="10")
    receive(database, clock, ids, item.id, "15")
    put_away(database, clock, ids, item.id, "10")
    with pytest.raises(ConflictError):
        put_away(database, clock, ids, item.id, "5")


def test_a_frozen_item_skips_ambient_locations(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids, storage="frozen")
    make_location(database, clock, ids, code="AMB-1", capacity="50", storage_requirement="ambient")
    cold = make_location(
        database, clock, ids, code="COLD-1", capacity="50", storage_requirement="frozen"
    )
    receive(database, clock, ids, item.id, "5")
    with database.transaction() as tx:
        ranked = putaway.candidates(tx, item_id=item.id, quantity=Quantity.parse("5"))
    assert [candidate.location.id for candidate in ranked] == [cold.id]


def test_a_location_that_forbids_mixing_takes_one_item_only(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    milk = make_item(database, clock, ids, sku="MILK-1")
    bread = make_item(database, clock, ids, sku="BREAD-1")
    single = make_location(database, clock, ids, code="SINGLE", capacity="50")
    mixed = make_location(database, clock, ids, code="MIXED", capacity="50", allow_mixed_items=True)
    receive(database, clock, ids, milk.id, "5")
    put_away(database, clock, ids, milk.id, "5")
    receive(database, clock, ids, bread.id, "5")
    move = put_away(database, clock, ids, bread.id, "5")
    # The single-item location stays out of it; both items share the mixed one.
    assert move.location_id != single.id
    assert move.location_id == mixed.id


def test_the_same_item_is_preferred_over_an_empty_location(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    first = make_location(database, clock, ids, code="A-01-01", capacity="50")
    make_location(database, clock, ids, code="B-01-01", capacity="50")
    receive(database, clock, ids, item.id, "10")
    put_away(database, clock, ids, item.id, "5")
    second = put_away(database, clock, ids, item.id, "5")
    assert second.location_id == first.id


def test_putaway_refuses_more_than_the_dock_holds(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    make_location(database, clock, ids, code="A-01-01", capacity="100")
    receive(database, clock, ids, item.id, "4")
    with pytest.raises(ConflictError):
        put_away(database, clock, ids, item.id, "5")


def test_a_named_location_that_cannot_take_it_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    make_location(database, clock, ids, code="A-01-01", capacity="100")
    too_small = make_location(database, clock, ids, code="B-01-01", capacity="1")
    receive(database, clock, ids, item.id, "10")
    with pytest.raises(ConflictError):
        put_away(database, clock, ids, item.id, "10", location_id=too_small.id)


def test_putaway_moves_stock_without_changing_the_total(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    make_location(database, clock, ids, code="A-01-01", capacity="100")
    receive(database, clock, ids, item.id, "7")
    put_away(database, clock, ids, item.id, "7")
    with database.transaction() as tx:
        assert stock.quantity_of(tx, item_id=item.id).milli == 7000
        assert putaway.unplaced(tx) == []


def test_lot_tracked_stock_needs_its_lot_named(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """A lot is part of the quantity, so putaway cannot drop it."""
    item = make_item(database, clock, ids)
    place = make_location(database, clock, ids, code="A-01-01", capacity="50")
    with database.transaction() as tx:
        lot = lot_store.create(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            spec=validate_spec(
                LotSpec,
                code="L-1",
                item_id=item.id,
                received_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
                expires_at=datetime(2027, 1, 15, tzinfo=timezone.utc),
            ),
        )
        stock.record(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            request=stock.MoveRequest(
                kind=MoveKind.RECEIPT,
                item_id=item.id,
                quantity=Quantity.parse("10"),
                reference_type="receipt",
                reference_id="rcp_1",
                lot_id=lot.id,
            ),
        )
    with pytest.raises(ConflictError):
        put_away(database, clock, ids, item.id, "10")
    with database.transaction() as tx:
        moved = putaway.place(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            item_id=item.id,
            quantity=Quantity.parse("10"),
            lot_id=lot.id,
        )
    assert moved.location_id == place.id
    with database.transaction() as tx:
        assert stock.quantity_of(tx, item_id=item.id).milli == 10000


def test_a_location_that_forbids_mixing_refuses_a_second_item(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """The rule is about what else is already there, not about the item being placed."""
    milk = make_item(database, clock, ids, sku="MILK-1")
    bread = make_item(database, clock, ids, sku="BREAD-1")
    single = make_location(
        database, clock, ids, code="S-01-01", capacity="100", allow_mixed_items=False
    )
    receive(database, clock, ids, milk.id, "5")
    put_away(database, clock, ids, milk.id, "5", location_id=single.id)
    receive(database, clock, ids, bread.id, "5")
    with pytest.raises(ConflictError):
        put_away(database, clock, ids, bread.id, "5")
