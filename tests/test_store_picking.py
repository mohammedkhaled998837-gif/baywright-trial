"""Picking: an open order becomes stock in staging, or a refusal."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.errors import ConflictError
from baywright.ids import CounterIdFactory
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.enums import LocationKind, MoveKind, OrderStatus, PartnerRole, RecordStatus
from baywright.spec.item import ItemSpec
from baywright.spec.location import LocationSpec
from baywright.spec.lot import LotSpec
from baywright.spec.order import OrderSpec
from baywright.spec.partner import PartnerSpec
from baywright.store import items as item_store
from baywright.store import locations as location_store
from baywright.store import lots as lot_store
from baywright.store import orders, picking, stock
from baywright.store import partners as partner_store

NOW = datetime(2026, 3, 1, 9, 0, tzinfo=timezone.utc)


def seed_shelf(database: Database, clock: FixedClock, ids: CounterIdFactory) -> tuple[str, str]:
    """An item on a pick location, plus a staging location to pick into."""
    item_spec = validate_spec(ItemSpec, sku="MILK-1", name="Milk 1L", shelf_life_days=30)
    pick_spec = validate_spec(
        LocationSpec, code="A-01-01", aisle=1, bay=1, level=1, capacity=Quantity.parse("100")
    )
    stage_spec = validate_spec(
        LocationSpec,
        code="STAGE-1",
        aisle=0,
        bay=0,
        level=0,
        capacity=Quantity.parse("500"),
        kind=LocationKind.STAGING,
    )
    customer_spec = validate_spec(
        PartnerSpec, code="CUS-1", name="Cafe", roles=(PartnerRole.CUSTOMER,)
    )
    with database.transaction() as tx:
        customer = partner_store.create(
            tx, ids=ids, clock=clock, actor="tester", spec=customer_spec
        )
        item = item_store.create(tx, ids=ids, clock=clock, actor="tester", spec=item_spec)
        place = location_store.create(tx, ids=ids, clock=clock, actor="tester", spec=pick_spec)
        location_store.create(tx, ids=ids, clock=clock, actor="tester", spec=stage_spec)
        lot = lot_store.create(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            spec=validate_spec(
                LotSpec,
                code="L-1",
                item_id=item.id,
                received_at=NOW - timedelta(days=1),
                expires_at=NOW + timedelta(days=20),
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
                item_id=item.id,
                quantity=Quantity.parse("10"),
                reference_type="receipt",
                reference_id="rcp_1",
                lot_id=lot.id,
                location_id=place.id,
            ),
        )
        return item.id, lot.id


def open_order(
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
            item_sku=item_store.require(tx, item_id).sku,
            quantity_milli=Quantity.parse(quantity).milli,
        )
        return orders.open_order(tx, ids=ids, clock=clock, actor="tester", order_id=order.id)


def pick_order(
    database: Database, clock: FixedClock, ids: CounterIdFactory, order_id: str
) -> picking.PickResult:
    """Pick one order in its own transaction, as the CLI does."""
    with database.transaction() as tx:
        return picking.pick(tx, ids=ids, clock=clock, actor="tester", order_id=order_id)


def test_a_pick_moves_stock_from_the_shelf_to_staging(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, lot = seed_shelf(database, clock, ids)
    order = open_order(database, clock, ids, item, "4")
    result = pick_order(database, clock, ids, order.id)
    assert result.moved.milli == 4000
    with database.transaction() as tx:
        staged = stock.quantity_of(tx, item_id=item, lot_id=lot, location_id=result.staging_id)
        total = stock.quantity_of(tx, item_id=item, lot_id=lot)
    assert staged.milli == 4000
    assert total.milli == 10000


def test_the_order_becomes_picked(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, _ = seed_shelf(database, clock, ids)
    order = open_order(database, clock, ids, item, "2")
    with database.transaction() as tx:
        picking.pick(tx, ids=ids, clock=clock, actor="tester", order_id=order.id)
        picked = orders.require(tx, order.id)
    assert picked.status is OrderStatus.PICKED


def test_a_short_order_is_refused_before_anything_moves(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, _ = seed_shelf(database, clock, ids)
    order = open_order(database, clock, ids, item, "50")
    with database.transaction() as tx, pytest.raises(ConflictError):
        picking.pick(tx, ids=ids, clock=clock, actor="tester", order_id=order.id)
    with database.transaction() as tx:
        assert stock.moves_for(tx, reference_type="order", reference_id=order.id) == []


def test_picking_twice_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, _ = seed_shelf(database, clock, ids)
    order = open_order(database, clock, ids, item, "2")
    pick_order(database, clock, ids, order.id)
    with database.transaction() as tx, pytest.raises(ConflictError):
        picking.pick(tx, ids=ids, clock=clock, actor="tester", order_id=order.id)


def test_a_pick_needs_a_staging_location(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, _ = seed_shelf(database, clock, ids)
    order = open_order(database, clock, ids, item, "2")
    with database.transaction() as tx:
        for place in location_store.list_locations(tx, kind=LocationKind.STAGING):
            location_store.set_status(
                tx,
                ids=ids,
                clock=clock,
                actor="tester",
                identifier=place.id,
                status=RecordStatus.ARCHIVED,
            )
    with database.transaction() as tx, pytest.raises(ConflictError):
        picking.pick(tx, ids=ids, clock=clock, actor="tester", order_id=order.id)
