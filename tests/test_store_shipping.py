"""Shipping: a picked order leaves staging, and an unpicked one is refused."""

from __future__ import annotations

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.errors import ConflictError
from baywright.ids import CounterIdFactory
from baywright.spec.enums import OrderStatus
from baywright.store import orders, packing, picking, shipping, stock
from tests.test_store_picking import open_order, seed_shelf


def ship_order(
    database: Database, clock: FixedClock, ids: CounterIdFactory, order_id: str
) -> shipping.Shipment:
    """Pick and ship one order in one transaction, the way the CLI does it."""
    with database.transaction() as tx:
        picking.pick(tx, ids=ids, clock=clock, actor="tester", order_id=order_id)
        packing.pack(tx, ids=ids, clock=clock, actor="tester", order_id=order_id)
        return shipping.ship(tx, ids=ids, clock=clock, actor="tester", order_id=order_id)


def test_shipping_takes_the_stock_out_of_the_warehouse(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, lot = seed_shelf(database, clock, ids)
    order = open_order(database, clock, ids, item, "4")
    shipment = ship_order(database, clock, ids, order.id)
    assert shipment.quantity.milli == 4000
    with database.transaction() as tx:
        assert stock.quantity_of(tx, item_id=item, lot_id=lot).milli == 6000


def test_the_order_is_shipped_afterwards(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, _ = seed_shelf(database, clock, ids)
    order = open_order(database, clock, ids, item, "2")
    ship_order(database, clock, ids, order.id)
    with database.transaction() as tx:
        shipped = orders.require(tx, order.id)
    assert shipped.status is OrderStatus.SHIPPED


def test_an_order_that_was_not_picked_cannot_ship(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, _ = seed_shelf(database, clock, ids)
    order = open_order(database, clock, ids, item, "2")
    with database.transaction() as tx, pytest.raises(ConflictError):
        shipping.ship(tx, ids=ids, clock=clock, actor="tester", order_id=order.id)


def test_shipping_twice_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    item, _ = seed_shelf(database, clock, ids)
    order = open_order(database, clock, ids, item, "2")
    ship_order(database, clock, ids, order.id)
    with database.transaction() as tx, pytest.raises(ConflictError):
        shipping.ship(tx, ids=ids, clock=clock, actor="tester", order_id=order.id)
