"""Correcting which partner a draft document belongs to.

Its own module because the receipt and order commands already fill their pages; the group
objects are imported from there so the commands sit under ``bay receipt`` and ``bay order``.
"""

from __future__ import annotations

import click

from baywright.cli.commands.orders import order_group
from baywright.cli.commands.receipts import receipt_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import document_partner, orders, receiving


@receipt_group.command("supplier")
@click.argument("number")
@click.option("--supplier", "supplier_code", required=True, help="Partner code of the supplier.")
@click.pass_obj
def receipt_supplier_command(app: AppContext, number: str, supplier_code: str) -> int:
    """Record which supplier a draft receipt came from."""
    receipt_id = app.read(lambda tx: receiving.require_by_number(tx, number).id)
    changed = app.write(
        document_partner.set_receipt_supplier,
        receipt_id=receipt_id,
        supplier_code=supplier_code,
    )
    if app.json_output:
        emit_json({"number": changed.number, "supplier": changed.after})
        return 0
    emit_line(f"{changed.number} came from {changed.after}")
    return 0


@order_group.command("customer")
@click.argument("number")
@click.option("--customer", "customer_code", required=True, help="Partner code of the customer.")
@click.pass_obj
def order_customer_command(app: AppContext, number: str, customer_code: str) -> int:
    """Record which customer a draft order is for."""
    order_id = app.read(lambda tx: orders.require_by_number(tx, number).id)
    changed = app.write(
        document_partner.set_order_customer,
        order_id=order_id,
        customer_code=customer_code,
    )
    if app.json_output:
        emit_json({"number": changed.number, "customer": changed.after})
        return 0
    emit_line(f"{changed.number} is for {changed.after}")
    return 0
