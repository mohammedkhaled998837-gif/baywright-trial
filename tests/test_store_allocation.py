"""Allocation: which lot an order line takes, and what it does when stock runs out."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.errors import NotFoundError
from baywright.ids import CounterIdFactory
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.enums import LocationKind, LotStatus, MoveKind, PartnerRole
from baywright.spec.item import ItemSpec
from baywright.spec.location import LocationSpec
from baywright.spec.lot import LotSpec
from baywright.spec.order import OrderSpec
from baywright.spec.partner import PartnerSpec
from baywright.store import allocation, orders, stock
from baywright.store import items as item_store
from baywright.store import locations as location_store
from baywright.store import lots as lot_store
from baywright.store import partners as partner_store

NOW = datetime(2026, 3, 1, 9, 0, tzinfo=timezone.utc)


def make_item(
    database: Database, clock: FixedClock, ids: CounterIdFactory, *, sku: str = "MILK-1"
) -> str:
    spec = validate_spec(ItemSpec, sku=sku, name=f"Item {sku}", shelf_life_days=30)
    with database.transaction() as tx:
        return item_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec).id


def make_location(
    database: Database, clock: FixedClock, ids: CounterIdFactory, *, code: str
) -> str:
    spec = validate_spec(
        LocationSpec, code=code, aisle=1, bay=1, level=1, capacity=Quantity.parse("500")
    )
    with database.transaction() as tx:
        return location_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec).id


def make_lot(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    item_id: str,
    *,
    code: str,
    received_days_ago: int,
    expires_in_days: int,
) -> str:
    spec = validate_spec(
        LotSpec,
        code=code,
        item_id=item_id,
        received_at=NOW - timedelta(days=received_days_ago),
        expires_at=NOW + timedelta(days=expires_in_days),
    )
    with database.transaction() as tx:
        return lot_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec).id


def stock_at(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    *,
    item_id: str,
    lot_id: str | None,
    location_id: str | None,
    quantity: str,
    customer_code: str = "CUS-1",
) -> None:
    with database.transaction() as tx:
        customer = partner_store.find_by_code(tx, customer_code)
        if customer is None:
            customer = partner_store.create(
                tx,
                ids=ids,
                clock=clock,
                actor="tester",
                spec=validate_spec(
                    PartnerSpec, code=customer_code, name="Cafe", roles=(PartnerRole.CUSTOMER,)
                ),
            )
        stock.record(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            request=stock.MoveRequest(
                kind=MoveKind.RECEIPT,
                owner_id=customer.id,
                item_id=item_id,
                quantity=Quantity.parse(quantity),
                reference_type="receipt",
                reference_id="rcp_1",
                lot_id=lot_id,
                location_id=location_id,
            ),
        )


def stock_lots(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    *,
    item_id: str,
    location_id: str,
    lots: tuple[str, ...],
    quantity: str,
) -> None:
    """Put the same quantity of each named lot on the shelf."""
    for lot in lots:
        stock_at(
            database,
            clock,
            ids,
            item_id=item_id,
            lot_id=lot,
            location_id=location_id,
            quantity=quantity,
        )


def make_order(
    database: Database, clock: FixedClock, ids: CounterIdFactory, item_id: str, quantity: str
) -> orders.Order:
    with database.transaction() as tx:
        customer = partner_store.require_by_code(tx, "CUS-1")
        order = orders.create(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            spec=validate_spec(OrderSpec, number="SO-1", customer_id=customer.id),
        )
        orders.add_line(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            order_id=order.id,
            item_sku="MILK-1",
            quantity_milli=Quantity.parse(quantity).milli,
        )
        return orders.open_order(tx, ids=ids, clock=clock, actor="tester", order_id=order.id)


def plan_for(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    item_id: str,
    quantity: str,
    *,
    strategy: allocation.Strategy = allocation.Strategy.FEFO,
) -> allocation.Plan:
    """Open an order for one item and plan it, which every test below needs."""
    order = make_order(database, clock, ids, item_id, quantity)
    with database.transaction() as tx:
        return allocation.plan_order(tx, order_id=order.id, strategy=strategy, now=NOW)


def test_fefo_takes_the_lot_that_expires_first(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    place = make_location(database, clock, ids, code="A-01-01")
    soon = make_lot(database, clock, ids, item, code="SOON", received_days_ago=1, expires_in_days=5)
    late = make_lot(
        database, clock, ids, item, code="LATE", received_days_ago=1, expires_in_days=60
    )
    stock_lots(
        database, clock, ids, item_id=item, location_id=place, lots=(soon, late), quantity="10"
    )
    plan = plan_for(database, clock, ids, item, "4")
    picks = plan.lines[0].picks
    assert [pick.lot_id for pick in picks] == [soon]
    assert picks[0].quantity.milli == 4000


def test_fifo_takes_the_lot_that_arrived_first(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    place = make_location(database, clock, ids, code="A-01-01")
    old = make_lot(database, clock, ids, item, code="OLD", received_days_ago=30, expires_in_days=60)
    new = make_lot(database, clock, ids, item, code="NEW", received_days_ago=1, expires_in_days=90)
    stock_lots(
        database, clock, ids, item_id=item, location_id=place, lots=(old, new), quantity="10"
    )
    plan = plan_for(database, clock, ids, item, "4", strategy=allocation.Strategy.FIFO)
    assert [pick.lot_id for pick in plan.lines[0].picks] == [old]


def test_a_line_is_split_across_lots_when_one_lot_is_not_enough(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    place = make_location(database, clock, ids, code="A-01-01")
    soon = make_lot(database, clock, ids, item, code="SOON", received_days_ago=1, expires_in_days=5)
    late = make_lot(
        database, clock, ids, item, code="LATE", received_days_ago=1, expires_in_days=60
    )
    stock_lots(
        database, clock, ids, item_id=item, location_id=place, lots=(soon, late), quantity="3"
    )
    plan = plan_for(database, clock, ids, item, "5")
    line = plan.lines[0]
    assert [pick.quantity.milli for pick in line.picks] == [3000, 2000]
    assert line.is_covered


def test_stock_on_hold_is_not_allocated(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    place = make_location(database, clock, ids, code="A-01-01")
    held = make_lot(database, clock, ids, item, code="HELD", received_days_ago=1, expires_in_days=5)
    stock_at(database, clock, ids, item_id=item, lot_id=held, location_id=place, quantity="10")
    with database.transaction() as tx:
        lot_store.set_status(
            tx, ids=ids, clock=clock, actor="tester", identifier=held, status=LotStatus.HOLD
        )
    plan = plan_for(database, clock, ids, item, "2")
    assert plan.lines[0].picks == []
    assert plan.lines[0].shortage.milli == 2000


def test_stock_on_the_dock_is_not_allocated(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    make_location(database, clock, ids, code="A-01-01")
    lot = make_lot(database, clock, ids, item, code="L-1", received_days_ago=1, expires_in_days=30)
    stock_at(database, clock, ids, item_id=item, lot_id=lot, location_id=None, quantity="10")
    plan = plan_for(database, clock, ids, item, "5")
    assert plan.lines[0].picks == []
    assert plan.shortage.milli == 5000
    assert not plan.is_covered


def test_a_shortage_is_reported_rather_than_hidden(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    place = make_location(database, clock, ids, code="A-01-01")
    lot = make_lot(database, clock, ids, item, code="L-1", received_days_ago=1, expires_in_days=30)
    stock_at(database, clock, ids, item_id=item, lot_id=lot, location_id=place, quantity="3")
    plan = plan_for(database, clock, ids, item, "8")
    assert plan.lines[0].allocated.milli == 3000
    assert plan.lines[0].shortage.milli == 5000


def test_picks_are_split_by_location_as_well_as_by_lot(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item = make_item(database, clock, ids)
    first = make_location(database, clock, ids, code="A-01-01")
    second = make_location(database, clock, ids, code="B-01-01")
    lot = make_lot(database, clock, ids, item, code="L-1", received_days_ago=1, expires_in_days=30)
    stock_at(database, clock, ids, item_id=item, lot_id=lot, location_id=first, quantity="4")
    stock_at(database, clock, ids, item_id=item, lot_id=lot, location_id=second, quantity="4")
    plan = plan_for(database, clock, ids, item, "6")
    assert len(plan.lines[0].picks) == 2
    assert plan.lines[0].allocated.milli == 6000


def test_planning_an_unknown_order_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    with database.transaction() as tx, pytest.raises(NotFoundError):
        allocation.plan_order(tx, order_id="ord_missing")


def test_two_lines_of_one_item_cannot_claim_the_same_stock(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """The second line sees what the first one took, so the shelf cannot go negative."""
    item = make_item(database, clock, ids)
    place = make_location(database, clock, ids, code="A-01-01")
    lot = make_lot(database, clock, ids, item, code="L-1", received_days_ago=1, expires_in_days=60)
    stock_at(
        database,
        clock,
        ids,
        item_id=item,
        lot_id=lot,
        location_id=place,
        quantity="5",
        customer_code="CUS-2",
    )
    with database.transaction() as tx:
        customer = partner_store.require_by_code(tx, "CUS-2")
        order = orders.create(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            spec=validate_spec(OrderSpec, number="SO-2", customer_id=customer.id),
        )
        for _ in range(2):
            orders.add_line(
                tx,
                ids=ids,
                clock=clock,
                actor="tester",
                order_id=order.id,
                item_sku="MILK-1",
                quantity_milli=Quantity.parse("5").milli,
            )
        opened = orders.open_order(tx, ids=ids, clock=clock, actor="tester", order_id=order.id)
        plan = allocation.plan_order(tx, order_id=opened.id, now=NOW)
    assert plan.lines[0].allocated.milli == 5000
    assert plan.lines[1].allocated.milli == 0
    assert plan.is_covered is False
    assert plan.shortage.milli == 5000


def test_staging_stock_and_expired_lots_are_not_offered(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """Stock picked for another order, and a lot that has gone off, are not shippable."""
    item = make_item(database, clock, ids)
    place = make_location(database, clock, ids, code="A-01-01")
    staging_spec = validate_spec(
        LocationSpec,
        code="STG-01",
        kind=LocationKind.STAGING,
        aisle=9,
        bay=1,
        level=1,
        capacity=Quantity.parse("500"),
    )
    with database.transaction() as tx:
        staging = location_store.create(
            tx, ids=ids, clock=clock, actor="tester", spec=staging_spec
        ).id
    picked = make_lot(
        database, clock, ids, item, code="PICKED", received_days_ago=2, expires_in_days=60
    )
    gone = make_lot(
        database, clock, ids, item, code="GONE", received_days_ago=40, expires_in_days=-1
    )
    stock_at(database, clock, ids, item_id=item, lot_id=picked, location_id=staging, quantity="10")
    stock_at(database, clock, ids, item_id=item, lot_id=gone, location_id=place, quantity="10")
    plan = plan_for(database, clock, ids, item, "4")
    assert plan.lines[0].picks == []
    assert plan.is_covered is False
