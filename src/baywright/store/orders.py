"""Customer orders: the demand that allocation answers.

An order is built as a draft and then opened. Opening it is what puts it in front
of allocation: a draft is still being typed, and allocating stock against a line
somebody is about to change would reserve the wrong thing.

Nothing in this module touches stock. It records what was asked for; the ledger
records what is there; allocation compares the two.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from baywright.clock import Clock, from_text, optional_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.enums import OrderStatus, PartnerRole
from baywright.spec.order import OrderLineSpec, OrderSpec
from baywright.store import exposure, locations, partners, records, stock_transfer, support
from baywright.store import items as item_store

ORDER_PREFIX: Final[str] = "ord"
LINE_PREFIX: Final[str] = "orl"


@dataclass(frozen=True, slots=True)
class Order:
    """A stored order header."""

    id: str
    number: str
    customer_id: str
    status: OrderStatus
    requested_at: datetime | None
    note: str | None
    created_at: datetime
    updated_at: datetime

    @property
    def is_open(self) -> bool:
        """Whether lines can still be added to this order."""
        return self.status is OrderStatus.DRAFT


@dataclass(frozen=True, slots=True)
class OrderLine:
    """One ordered line: an item and how much of it."""

    id: str
    order_id: str
    line_no: int
    item_id: str
    quantity: Quantity


def _to_order(row: sqlite3.Row) -> Order:
    return Order(
        id=str(row["id"]),
        number=str(row["number"]),
        customer_id=str(row["customer_id"]),
        status=OrderStatus(str(row["status"])),
        requested_at=support.stamp_or_none(row["requested_at"]),
        note=support.text_or_none(row["note"]),
        created_at=from_text(str(row["created_at"])),
        updated_at=from_text(str(row["updated_at"])),
    )


def _to_line(row: sqlite3.Row) -> OrderLine:
    return OrderLine(
        id=str(row["id"]),
        order_id=str(row["order_id"]),
        line_no=int(row["line_no"]),
        item_id=str(row["item_id"]),
        quantity=Quantity(int(row["quantity_milli"])),
    )


_RECORDS = records.CodeStore(
    table="outbound_order", entity="order", mapper=_to_order, code_column="number"
)
_LINES = records.DocumentStore(
    line_table="order_line", parent_column="order_id", entity="order line", line_mapper=_to_line
)


def create(tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, spec: OrderSpec) -> Order:
    """Open a draft order for a customer, refusing a number already used."""
    customer = partners.require_role(
        tx, partner_id=spec.customer_id, role=PartnerRole.CUSTOMER, purpose="an order"
    )
    _refuse_a_held_customer(tx, customer=customer.code, allow=spec.allow_over_limit)
    return _RECORDS.create_unique(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        code=spec.number,
        prefix=ORDER_PREFIX,
        values={
            "number": spec.number,
            "customer_id": customer.id,
            "status": OrderStatus.DRAFT.value,
            "requested_at": optional_text(spec.requested_at),
            "note": spec.note,
        },
        detail={"number": spec.number, "customer_id": customer.id},
    )


def _refuse_a_held_customer(tx: Transaction, *, customer: str, allow: bool) -> None:
    """Stop a new order from a customer who is already over their credit limit.

    The check is at intake, where a person can still answer it, rather than at shipping,
    where the goods are already picked. ``allow`` is the deliberate exception: somebody
    with the authority to take the risk says so on the command that takes it.
    """
    hold = exposure.hold_for(tx, customer=customer)
    if hold.manual:
        raise ConflictError(
            f"{customer} is on credit hold: {hold.reason or 'no reason recorded'}",
            customer=customer,
            hint=f"bay partner release {customer}",
        )
    if allow or not hold.over_limit:
        return
    raise ConflictError(
        f"{customer} is over their credit limit",
        customer=customer,
        open=hold.open.format(),
        limit="" if hold.limit is None else hold.limit.format(),
        over=hold.over.format(),
        hint="settle the open bills, raise the limit, or pass --allow-over-limit",
    )


def get(tx: Transaction, order_id: str) -> Order | None:
    """The order with this identifier, or ``None``."""
    return _RECORDS.get(tx, order_id)


def require(tx: Transaction, order_id: str) -> Order:
    """The order with this identifier, or a typed not-found error."""
    return _RECORDS.require(tx, order_id)


def find_by_number(tx: Transaction, number: str) -> Order | None:
    """The order with this number, or ``None``."""
    return _RECORDS.find_by_code(tx, number)


def require_by_number(tx: Transaction, number: str) -> Order:
    """The order with this number, or a typed not-found error."""
    return _RECORDS.require_by_code(tx, number)


def list_orders(
    tx: Transaction,
    *,
    status: OrderStatus | None = None,
    customer_id: str | None = None,
    limit: int | None = None,
) -> list[Order]:
    """Orders newest first, optionally narrowed to a status or a customer."""
    return _RECORDS.page(
        tx,
        filters=[("status", support.enum_value(status)), ("customer_id", customer_id)],
        order_by="created_at DESC, number",
        limit=limit,
    )


def add_line(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    order_id: str,
    item_sku: str,
    quantity_milli: int,
) -> OrderLine:
    """Add one line to a draft order, numbered after the lines already there.

    The store resolves the SKU, so a command that takes a line does not repeat
    the same lookup before it can call this.
    """
    spec = validate_spec(
        OrderLineSpec,
        item_id=item_store.require_by_sku(tx, item_sku).id,
        quantity_milli=quantity_milli,
    )
    order = require(tx, order_id)
    if not order.is_open:
        raise ConflictError(
            "only a draft order takes new lines", status=order.status.value, order_id=order_id
        )
    item = item_store.require(tx, spec.item_id)
    return _LINES.add_line(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        header_id=order_id,
        prefix=LINE_PREFIX,
        values={"order_id": order_id, "item_id": item.id, "quantity_milli": spec.quantity_milli},
        detail={
            "order_id": order_id,
            "item_id": item.id,
            "quantity": Quantity(spec.quantity_milli).format(),
        },
    )


def require_line(tx: Transaction, line_id: str) -> OrderLine:
    """The line with this identifier, or a typed not-found error."""
    return _LINES.require_line(tx, line_id)


# The document store already reads numbered lines in order; the module re-exports
# that reader rather than wrapping it in a copy of itself.
lines_of = _LINES.lines_of


def open_order(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, order_id: str
) -> Order:
    """Open a draft order so allocation can see it, refusing an empty one.

    The order is read here rather than passed in: a caller holding a record from
    an earlier read could otherwise open an order somebody has already cancelled,
    because the status check would run against the stale copy.
    """
    order = require(tx, order_id)
    if order.status is not OrderStatus.DRAFT:
        raise ConflictError(
            "only a draft order can be opened", status=order.status.value, order_id=order.id
        )
    if not lines_of(tx, order.id):
        raise ConflictError("an order needs at least one line", order_id=order.id)
    return _set_status(
        tx, ids=ids, clock=clock, actor=actor, order=order, status=OrderStatus.OPEN, action="open"
    )


def ensure_status(order: Order, *, expected: OrderStatus, purpose: str) -> Order:
    """Refuse an action that needs the order in a particular status.

    Allocation, picking and shipping each start from a different status, and the
    refusal has to say which step refused. Written once so a new step cannot
    check one status and then act as though it were another.
    """
    if order.status is not expected:
        raise ConflictError(
            f"{purpose} needs an order that is {expected.value}, this one is {order.status.value}",
            status=order.status.value,
            order_id=order.id,
        )
    return order


def shipped_quantity(tx: Transaction, order_id: str) -> Quantity:
    return Quantity(
        tx.count(
            """SELECT COALESCE(-SUM(quantity_milli),0) FROM stock_move
        WHERE reference_type='order' AND reference_id=? AND kind='shipment'""",
            (order_id,),
        )
    )


def _return_picks(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, order: Order, put_back: str | None
) -> None:
    """Release only the stock not needed by other picks of the same owner and lot."""
    rows = tx.query_all(
        """
        SELECT l.code, i.sku, m.item_id,m.lot_id,
          SUM(CASE WHEN o.id=? THEN m.quantity_milli ELSE 0 END) AS picked,
          SUM(CASE WHEN o.id<>? THEN m.quantity_milli ELSE 0 END) AS others,
          COALESCE(s.quantity_milli,0) AS held
        FROM stock_move m JOIN location l ON l.id=m.location_id
        JOIN item i ON i.id=m.item_id JOIN outbound_order o ON o.id=m.reference_id
        LEFT JOIN stock_on_hand s ON s.location_id=l.id AND s.item_id=m.item_id
          AND s.lot_id IS m.lot_id AND s.owner_id=m.owner_id
        WHERE m.reference_type='order' AND o.status='picked' AND l.kind='staging'
          AND m.owner_id=?
        GROUP BY m.location_id,m.item_id,m.lot_id HAVING picked>0
    """,
        (order.id, order.id, order.customer_id),
    )
    for row in rows:
        spare = row["held"] - row["others"]
        if spare < 0:
            raise ConflictError(
                f"{row['code']} does not cover other picked orders for {row['sku']}"
            )
        if not spare:
            continue
        if put_back is None:
            original = tx.query_one(
                """SELECT l.code FROM stock_move m JOIN location l
               ON l.id=m.location_id WHERE m.reference_type='order' AND m.reference_id=?
               AND m.quantity_milli<0 AND m.kind='pick' AND m.item_id=? AND m.lot_id IS ?
               ORDER BY m.occurred_at LIMIT 1""",
                (order.id, row["item_id"], row["lot_id"]),
            )
            place = "PLACE" if original is None else original["code"]
            raise ConflictError(
                "only a draft or open order can be cancelled without returning picked stock",
                hint=f"bay order cancel {order.number} --put-back {place}",
            )
        if not locations.require_by_code(tx, put_back).kind.stores_stock:
            raise ConflictError("put picked stock back on a storage shelf")
        stock_transfer.transfer(
            tx,
            ids=ids,
            clock=clock,
            actor=actor,
            item_id=row["item_id"],
            sku=row["sku"],
            lot_id=row["lot_id"],
            infer_lot=False,  # The pick records an exact lot, including an unlabelled balance.
            owner_id=order.customer_id,
            quantity=Quantity(min(spare, row["picked"])),
            source_code=row["code"],
            target_code=put_back,
            note=f"cancel order {order.number}",
        )


def cancel(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    order_id: str,
    put_back: str | None = None,
) -> Order:
    """Close an unshipped order once any outstanding picks have been returned."""
    order = require(tx, order_id)
    if order.status is OrderStatus.PICKED:
        _return_picks(tx, ids=ids, clock=clock, actor=actor, order=order, put_back=put_back)
    elif order.status not in {OrderStatus.DRAFT, OrderStatus.OPEN}:
        raise ConflictError(
            "only a draft or open order can be cancelled after picking is closed",
            status=order.status.value,
            order_id=order.id,
        )
    tx.execute("DELETE FROM reservation WHERE order_id = ?", (order.id,))
    return _set_status(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        order=order,
        status=OrderStatus.CANCELLED,
        action="cancel",
    )


def _set_status(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    order: Order,
    status: OrderStatus,
    action: str,
) -> Order:
    """Move an order to a new status and record the transition."""
    return _RECORDS.transition(
        tx, ids=ids, clock=clock, actor=actor, record=order, status=status, action=action
    )


_PICKED: Final[tuple[OrderStatus, OrderStatus, str, str]] = (
    OrderStatus.OPEN,
    OrderStatus.PICKED,
    "pick",
    "only an open order can be marked picked",
)
_SHIPPED: Final[tuple[OrderStatus, OrderStatus, str, str]] = (
    OrderStatus.PICKED,
    OrderStatus.SHIPPED,
    "ship",
    "only a picked order can be shipped",
)


def _advance_to(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    order: Order,
    step: tuple[OrderStatus, OrderStatus, str, str],
) -> Order:
    """Move an order through one named step of its life."""
    expected, status, action, refusal = step
    return _advance(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        order=order,
        expected=expected,
        status=status,
        action=action,
        refusal=refusal,
    )


def mark_picked(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, order: Order
) -> Order:
    """Record that every line of this order has been picked into staging."""
    return _advance_to(tx, ids=ids, clock=clock, actor=actor, order=order, step=_PICKED)


def mark_shipped(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, order: Order
) -> Order:
    """Record that this order has left the building."""
    return _advance_to(tx, ids=ids, clock=clock, actor=actor, order=order, step=_SHIPPED)


def _advance(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    order: Order,
    expected: OrderStatus,
    status: OrderStatus,
    action: str,
    refusal: str,
) -> Order:
    """Refuse the move unless the order is in the status it must leave from, then record it."""
    if order.status is not expected:
        raise ConflictError(refusal, status=order.status.value, order_id=order.id)
    return _set_status(
        tx, ids=ids, clock=clock, actor=actor, order=order, status=status, action=action
    )
