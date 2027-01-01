"""Commands for customer orders: the demand stock is allocated against.

An order is addressed by its own number. Lines name items by SKU, and opening an
order is the step that puts it in front of allocation: a draft is still being
typed, and allocating against a line somebody is about to change would reserve
the wrong stock.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from functools import partial

import click

from baywright.cli.commands.documents import show_document
from baywright.cli.commands.lots import expiry_from_date
from baywright.cli.context import AppContext
from baywright.cli.options import ITEM_OPTION, LIMIT_OPTION, QUANTITY_OPTION
from baywright.cli.render import emit_outcome, emit_records
from baywright.cli.render.outbound_records import (
    ORDER_HEADERS,
    ORDER_LINE_HEADERS,
    order_dict,
    order_line_dict,
    order_line_row,
    order_row,
)
from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.errors import NotFoundError
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.enums import OrderStatus
from baywright.spec.order import OrderSpec
from baywright.store import items as item_store
from baywright.store import orders
from baywright.store import partners as partner_store


@click.group("order")
def order_group() -> None:
    """Customer orders: what has been asked for."""


def require_order(tx: Transaction, number: str) -> orders.Order:
    """The order with this number, or a typed not-found error."""
    found = orders.find_by_number(tx, number)
    if found is None:
        raise NotFoundError("no order has this number", number=number)
    return found


def _open(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    customer_code: str,
    requested_at: datetime | None,
    note: str | None,
    allow_over_limit: bool = False,
) -> tuple[orders.Order, str]:
    """Create a draft order for a customer named by its code."""
    customer = partner_store.require_by_code(tx, customer_code)
    spec = validate_spec(
        OrderSpec,
        number=number,
        customer_id=customer.id,
        requested_at=requested_at,
        note=note,
        allow_over_limit=allow_over_limit,
    )
    return orders.create(tx, ids=ids, clock=clock, actor=actor, spec=spec), customer.code


def _add_line(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    item_sku: str,
    quantity_milli: int,
) -> tuple[orders.OrderLine, str]:
    """Add a line to a draft order, naming the item by its SKU."""
    order = require_order(tx, number)
    line = orders.add_line(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        order_id=order.id,
        item_sku=item_sku,
        quantity_milli=quantity_milli,
    )
    return line, item_sku


@order_group.command("add")
@click.option("--number", required=True, help="Order number, unique.")
@click.option("--customer", "customer_code", required=True, help="Customer code.")
@click.option("--requested", default=None, help="Requested date as YYYY-MM-DD.")
@click.option("--note", default=None, help="Free text kept with the order.")
@click.option(
    "--allow-over-limit",
    "allow_over_limit",
    is_flag=True,
    help="Take the order even though the customer is already over their credit limit.",
)
@click.pass_obj
def order_add(
    app: AppContext,
    number: str,
    customer_code: str,
    requested: str | None,
    note: str | None,
    allow_over_limit: bool,
) -> int:
    """Open a draft order."""
    order, code = app.write(
        _open,
        number=number,
        customer_code=customer_code,
        requested_at=None if requested is None else expiry_from_date(requested, field="requested"),
        note=note,
        allow_over_limit=allow_over_limit,
    )
    emit_outcome(
        app,
        order,
        message=f"order {order.number} opened for {code} (draft)",
        as_dict=order_dict,
    )
    return 0


@order_group.command("add-line")
@click.argument("number")
@ITEM_OPTION
@QUANTITY_OPTION
@click.pass_obj
def order_add_line(app: AppContext, number: str, item_sku: str, quantity: str) -> int:
    """Add a line to a draft order."""
    line, sku = app.write(
        _add_line,
        number=number,
        item_sku=item_sku,
        quantity_milli=Quantity.parse(quantity).milli,
    )
    emit_outcome(
        app,
        line,
        message=f"line {line.line_no} added to {number}: {line.quantity.format()} {sku}",
        as_dict=order_line_dict,
    )
    return 0


OrderStep = Callable[..., orders.Order]


def _advance_order(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    step: OrderStep,
) -> orders.Order:
    """Run one step of an order's life on the order with this number.

    Opening and cancelling differ only in the store call they make, so the
    lookup, the identity arguments and the announcement are written once.
    """
    order = require_order(tx, number)
    return step(tx, ids=ids, clock=clock, actor=actor, order_id=order.id)


def _announce(app: AppContext, order: orders.Order) -> int:
    """Report where the order now stands."""
    emit_outcome(
        app, order, message=f"order {order.number} is now {order.status.value}", as_dict=order_dict
    )
    return 0


@order_group.command("open")
@click.argument("number")
@click.pass_obj
def order_open(app: AppContext, number: str) -> int:
    """Open a draft order so allocation can see it."""
    return _announce(app, app.write(_advance_order, number=number, step=orders.open_order))


@order_group.command("cancel")
@click.argument("number")
@click.option("--put-back", metavar="PLACE", help="Return outstanding picks here.")
@click.pass_obj
def order_cancel(app: AppContext, number: str, put_back: str | None) -> int:
    """Cancel an order, returning any units still in staging."""
    return _announce(
        app,
        app.write(_advance_order, number=number, step=partial(orders.cancel, put_back=put_back)),
    )


@order_group.command("show")
@click.argument("number")
@click.pass_obj
def order_show(app: AppContext, number: str) -> int:
    """Show one order with its lines."""
    database = app.require_database()
    order = require_order(database.read(), number)
    lines = orders.lines_of(database.read(), order.id)
    customer = partner_store.require(database.read(), order.customer_id)
    skus = item_store.skus_by_id(database.read())
    shipped = orders.shipped_quantity(database.read(), order.id).format()
    return show_document(
        app,
        key="order",
        headers=(*ORDER_HEADERS, "SHIPPED")
        if order.status == OrderStatus.SHIPPED
        else ORDER_HEADERS,
        header_row=[
            *order_row(order, customer_label=customer.code),
            *([shipped] if order.status == OrderStatus.SHIPPED else []),
        ],
        header_dict={**order_dict(order), "shipped": shipped},
        line_headers=ORDER_LINE_HEADERS,
        lines=lines,
        line_row=lambda line: order_line_row(line, item_label=skus.get(line.item_id)),
        line_dict=order_line_dict,
    )


@order_group.command("list")
@click.option("--status", type=click.Choice([s.value for s in OrderStatus]), default=None)
@click.option("--customer", "customer_code", default=None, help="Only this customer's orders.")
@LIMIT_OPTION
@click.pass_obj
def order_list(app: AppContext, status: str | None, customer_code: str | None, limit: int) -> int:
    """List orders newest first."""
    database = app.require_database()
    customer_id = None
    if customer_code is not None:
        customer_id = partner_store.require_by_code(database.read(), customer_code).id
    found = orders.list_orders(
        database.read(),
        status=None if status is None else OrderStatus(status),
        customer_id=customer_id,
        limit=limit,
    )
    codes = partner_store.codes_by_id(database.read())
    emit_records(
        app,
        found,
        key="orders",
        headers=ORDER_HEADERS,
        row=lambda entry: order_row(entry, customer_label=codes.get(entry.customer_id)),
        as_dict=order_dict,
        empty="no orders",
    )
    return 0
