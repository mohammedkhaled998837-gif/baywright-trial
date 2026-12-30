"""Customer orders: building the demand, opening it and closing it."""

from __future__ import annotations

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.errors import ConflictError, NotFoundError
from baywright.ids import CounterIdFactory
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.enums import OrderStatus, PartnerRole
from baywright.spec.item import ItemSpec
from baywright.spec.order import OrderSpec
from baywright.spec.partner import PartnerSpec
from baywright.store import items as item_store
from baywright.store import orders
from baywright.store import partners as partner_store


def make_partner(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    *,
    code: str = "CUS-1",
    roles: tuple[PartnerRole, ...] = (PartnerRole.CUSTOMER,),
) -> str:
    spec = validate_spec(PartnerSpec, code=code, name=code, roles=roles)
    with database.transaction() as tx:
        return partner_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec).id


def make_item(
    database: Database, clock: FixedClock, ids: CounterIdFactory, *, sku: str = "BOLT-M8"
) -> str:
    spec = validate_spec(ItemSpec, sku=sku, name=sku)
    with database.transaction() as tx:
        return item_store.create(tx, ids=ids, clock=clock, actor="tester", spec=spec).id


def make_order(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    customer_id: str,
    *,
    number: str = "SO-1001",
) -> orders.Order:
    spec = validate_spec(OrderSpec, number=number, customer_id=customer_id)
    with database.transaction() as tx:
        return orders.create(tx, ids=ids, clock=clock, actor="tester", spec=spec)


def add_line(
    database: Database,
    clock: FixedClock,
    ids: CounterIdFactory,
    order_id: str,
    item_id: str,
    *,
    quantity: str = "5",
) -> orders.OrderLine:
    with database.transaction() as tx:
        return orders.add_line(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            order_id=order_id,
            item_sku=item_store.require(tx, item_id).sku,
            quantity_milli=Quantity.parse(quantity).milli,
        )


def test_an_order_opens_as_a_draft(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    customer = make_partner(database, clock, ids)
    order = make_order(database, clock, ids, customer)
    assert order.status is OrderStatus.DRAFT
    assert order.is_open


def test_a_partner_that_is_not_a_customer_cannot_order(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    supplier = make_partner(database, clock, ids, code="SUP-1", roles=(PartnerRole.SUPPLIER,))
    with pytest.raises(ConflictError):
        make_order(database, clock, ids, supplier)


def test_an_unknown_customer_is_refused(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    spec = validate_spec(OrderSpec, number="SO-1", customer_id="prt_missing")
    with database.transaction() as tx, pytest.raises(NotFoundError):
        orders.create(tx, ids=ids, clock=clock, actor="tester", spec=spec)


def test_an_order_number_cannot_be_reused(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    customer = make_partner(database, clock, ids)
    make_order(database, clock, ids, customer)
    with pytest.raises(ConflictError):
        make_order(database, clock, ids, customer)


def test_lines_are_numbered_in_order(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    customer = make_partner(database, clock, ids)
    item = make_item(database, clock, ids)
    order = make_order(database, clock, ids, customer)
    first = add_line(database, clock, ids, order.id, item)
    second = add_line(database, clock, ids, order.id, item, quantity="2.5")
    assert (first.line_no, second.line_no) == (1, 2)
    assert second.quantity.milli == 2500


def test_an_empty_order_cannot_be_opened(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    customer = make_partner(database, clock, ids)
    order = make_order(database, clock, ids, customer)
    with database.transaction() as tx, pytest.raises(ConflictError):
        orders.open_order(tx, ids=ids, clock=clock, actor="tester", order_id=order.id)


def test_an_opened_order_takes_no_more_lines(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    customer = make_partner(database, clock, ids)
    item = make_item(database, clock, ids)
    order = make_order(database, clock, ids, customer)
    add_line(database, clock, ids, order.id, item)
    with database.transaction() as tx:
        opened = orders.open_order(tx, ids=ids, clock=clock, actor="tester", order_id=order.id)
    assert opened.status is OrderStatus.OPEN
    with pytest.raises(ConflictError):
        add_line(database, clock, ids, order.id, item)


def test_an_order_can_be_cancelled_once(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    customer = make_partner(database, clock, ids)
    order = make_order(database, clock, ids, customer)
    with database.transaction() as tx:
        cancelled = orders.cancel(tx, ids=ids, clock=clock, actor="tester", order_id=order.id)
    assert cancelled.status is OrderStatus.CANCELLED
    with database.transaction() as tx, pytest.raises(ConflictError):
        orders.cancel(tx, ids=ids, clock=clock, actor="tester", order_id=order.id)


def test_orders_are_listed_by_status(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    customer = make_partner(database, clock, ids)
    item = make_item(database, clock, ids)
    first = make_order(database, clock, ids, customer, number="SO-1")
    make_order(database, clock, ids, customer, number="SO-2")
    add_line(database, clock, ids, first.id, item)
    with database.transaction() as tx:
        orders.open_order(tx, ids=ids, clock=clock, actor="tester", order_id=first.id)
        open_orders = orders.list_orders(tx, status=OrderStatus.OPEN)
        drafts = orders.list_orders(tx, status=OrderStatus.DRAFT)
    assert [order.number for order in open_orders] == ["SO-1"]
    assert [order.number for order in drafts] == ["SO-2"]
