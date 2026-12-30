"""One mapping and one table row per outbound record.

An order, its lines, and the allocation that says which stock fills them.
"""

from __future__ import annotations

from baywright.cli.render.inbound_records import document_dict
from baywright.store.allocation import Pick
from baywright.store.orders import Order, OrderLine

ORDER_HEADERS = ("NUMBER", "CUSTOMER", "STATUS", "REQUESTED")
ORDER_LINE_HEADERS = ("LINE", "ITEM", "QUANTITY")
ALLOCATION_HEADERS = ("LINE", "ITEM", "LOT", "LOCATION", "QUANTITY")


def order_dict(order: Order) -> dict[str, object]:
    """The order header as a JSON-ready mapping."""
    return {
        **document_dict(order),
        "customer_id": order.customer_id,
        "requested_at": None if order.requested_at is None else order.requested_at.isoformat(),
        "note": order.note,
    }


def order_row(order: Order, *, customer_label: str | None = None) -> list[str]:
    """The order header as one table row, naming the customer by its code."""
    return [
        order.number,
        customer_label or order.customer_id,
        order.status.value,
        "" if order.requested_at is None else order.requested_at.date().isoformat(),
    ]


def order_line_dict(line: OrderLine) -> dict[str, object]:
    """One order line as a JSON-ready mapping."""
    return {
        "id": line.id,
        "order_id": line.order_id,
        "line_no": line.line_no,
        "item_id": line.item_id,
        "quantity": line.quantity.format(),
    }


def order_line_row(line: OrderLine, *, item_label: str | None = None) -> list[str]:
    """One order line as a table row, naming the item by its SKU."""
    return [str(line.line_no), item_label or line.item_id, line.quantity.format()]


def allocation_dict(pick: Pick) -> dict[str, object]:
    """One proposed pick as a JSON-ready mapping."""
    return {
        "line_no": pick.line_no,
        "item_id": pick.item_id,
        "lot_id": pick.lot_id,
        "location_id": pick.location_id,
        "quantity": pick.quantity.format(),
    }


def allocation_row(
    pick: Pick,
    *,
    item_label: str | None = None,
    lot_label: str | None = None,
    location_label: str | None = None,
) -> list[str]:
    """One proposed pick as a table row, with the codes an operator reads."""
    return [
        str(pick.line_no),
        item_label or pick.item_id,
        lot_label or "",
        location_label or pick.location_id,
        pick.quantity.format(),
    ]
