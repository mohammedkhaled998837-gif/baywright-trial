"""Commands for receipts: what a supplier delivered, and posting it into stock.

A receipt is addressed by the supplier's own delivery number, because that is
what the operator reads off the paperwork. Lines name items by SKU and suppliers
by code, and posting is the one command that changes stock.
"""

from __future__ import annotations

from datetime import datetime

import click

from baywright.cli.commands.documents import show_document
from baywright.cli.commands.lots import expiry_from_date
from baywright.cli.context import AppContext
from baywright.cli.options import ITEM_OPTION, LIMIT_OPTION, QUANTITY_OPTION
from baywright.cli.render import emit_outcome, emit_records
from baywright.cli.render.inbound_records import (
    LINE_HEADERS,
    RECEIPT_HEADERS,
    receipt_dict,
    receipt_line_dict,
    receipt_line_row,
    receipt_row,
)
from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.errors import NotFoundError
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.enums import ReceiptStatus
from baywright.spec.receipt import ReceiptSpec
from baywright.store import items as item_store
from baywright.store import ownership, receiving
from baywright.store import partners as partner_store


@click.group("receipt")
def receipt_group() -> None:
    """Receipts: the documents that bring stock in."""


def _require_receipt(tx: Transaction, number: str) -> receiving.Receipt:
    """The receipt with this number, or a typed not-found error."""
    receipt = receiving.find_by_number(tx, number)
    if receipt is None:
        raise NotFoundError("no receipt has this number", number=number)
    return receipt


def _open_receipt(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    supplier_code: str,
    customer: str | None,
    expected_at: datetime | None,
    note: str | None,
) -> tuple[receiving.Receipt, str]:
    """Open a draft receipt for a supplier named by its code."""
    supplier = partner_store.require_by_code(tx, supplier_code)
    spec = validate_spec(
        ReceiptSpec,
        number=number,
        supplier_id=supplier.id,
        customer_id=None if customer is None else partner_store.require_by_code(tx, customer).id,
        expected_at=expected_at,
        note=note,
    )
    return receiving.create(tx, ids=ids, clock=clock, actor=actor, spec=spec), supplier.code


def _add_line(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    item_sku: str,
    quantity_milli: int,
    lot_code: str | None,
    expires_at: datetime | None,
) -> tuple[receiving.ReceiptLine, str]:
    """Add a line to a draft receipt, naming the item by its SKU."""
    receipt = _require_receipt(tx, number)
    line = receiving.add_line(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        receipt_id=receipt.id,
        item_sku=item_sku,
        quantity_milli=quantity_milli,
        lot_code=lot_code,
        expires_at=expires_at,
    )
    return line, item_sku


def _post_receipt(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, number: str
) -> tuple[receiving.Receipt, int, Quantity]:
    """Post a receipt and report what it put into stock."""
    receipt = _require_receipt(tx, number)
    posted = receiving.post(tx, ids=ids, clock=clock, actor=actor, receipt_id=receipt.id)
    lines = receiving.lines_of(tx, posted.id)
    total = Quantity(sum(line.quantity.milli for line in lines))
    return posted, len(lines), total


@receipt_group.command("add")
@click.option("--number", required=True, help="The supplier's delivery number, unique.")
@click.option("--supplier", "supplier_code", required=True, help="Supplier code.")
@click.option("--expected", default=None, help="Expected delivery date as YYYY-MM-DD.")
@click.option("--customer", help="Customer who owns the stock. Omit for unassigned stock.")
@click.option("--note", default=None, help="Free text kept with the receipt.")
@click.pass_obj
def receipt_add(
    app: AppContext,
    number: str,
    supplier_code: str,
    customer: str | None,
    expected: str | None,
    note: str | None,
) -> int:
    """Open a draft receipt."""
    receipt, code = app.write(
        _open_receipt,
        number=number,
        supplier_code=supplier_code,
        customer=customer,
        expected_at=None if expected is None else expiry_from_date(expected, field="expected"),
        note=note,
    )
    emit_outcome(
        app,
        receipt,
        message=f"receipt {receipt.number} opened for {code} (draft)",
        as_dict=receipt_dict,
    )
    return 0


@receipt_group.command("add-line")
@click.argument("number")
@ITEM_OPTION
@QUANTITY_OPTION
@click.option("--lot", "lot_code", default=None, help="Supplier lot code, if there is one.")
@click.option("--expires", default=None, help="Expiry date as YYYY-MM-DD.")
@click.pass_obj
def receipt_add_line(
    app: AppContext,
    number: str,
    item_sku: str,
    quantity: str,
    lot_code: str | None,
    expires: str | None,
) -> int:
    """Add a line to a draft receipt."""
    line, sku = app.write(
        _add_line,
        number=number,
        item_sku=item_sku,
        quantity_milli=Quantity.parse(quantity).milli,
        lot_code=lot_code,
        expires_at=None if expires is None else expiry_from_date(expires),
    )
    emit_outcome(
        app,
        line,
        message=f"line {line.line_no} added to {number}: {line.quantity.format()} {sku}",
        as_dict=receipt_line_dict,
    )
    return 0


def _cancel_receipt(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, number: str
) -> receiving.Receipt:
    """Cancel the draft with this number."""
    found = receiving.require_by_number(tx, number)
    return receiving.cancel(tx, ids=ids, clock=clock, actor=actor, receipt_id=found.id)


@receipt_group.command("post")
@click.argument("number")
@click.pass_obj
def receipt_post(app: AppContext, number: str) -> int:
    """Post a draft receipt into stock."""
    receipt, line_count, total = app.write(_post_receipt, number=number)
    warning = (
        ""
        if receipt.customer_id
        else "Nobody will be billed for this stock. "
        f"Use bay receipt assign {number} --customer CODE"
    )
    emit_outcome(
        app,
        receipt,
        message=(
            f"receipt {receipt.number} posted "
            f"({line_count} lines, {total.format()} units into stock)"
            + (f"\n{warning}" if warning else "")
        ),
        as_dict=lambda row: {**receipt_dict(row), **({"warning": warning} if warning else {})},
    )
    return 0


@receipt_group.command("assign")
@click.argument("number")
@click.option("--customer", required=True)
@click.pass_obj
def receipt_assign(app: AppContext, number: str, customer: str) -> int:
    """Give an unassigned posted receipt and its storage a customer."""
    receipt, departed = app.write(ownership.assign, number=number, customer=customer)
    emit_outcome(
        app,
        receipt,
        message="\n".join([f"receipt {number} assigned to {customer}", *departed]),
        as_dict=lambda row: {**receipt_dict(row), "customer": customer, "departed": departed},
    )
    return 0


@receipt_group.command("cancel")
@click.argument("number")
@click.pass_obj
def receipt_cancel(app: AppContext, number: str) -> int:
    """Cancel a draft receipt that will not be posted."""
    receipt = app.write(_cancel_receipt, number=number)
    emit_outcome(
        app,
        receipt,
        message=f"receipt {receipt.number} cancelled; the number is kept and never reused",
        as_dict=receipt_dict,
    )
    return 0


@receipt_group.command("show")
@click.argument("number")
@click.pass_obj
def receipt_show(app: AppContext, number: str) -> int:
    """Show one receipt with its lines."""
    database = app.require_database()
    receipt = _require_receipt(database.read(), number)
    lines = receiving.lines_of(database.read(), receipt.id)
    supplier = partner_store.require(database.read(), receipt.supplier_id)
    skus = item_store.skus_by_id(database.read())
    return show_document(
        app,
        key="receipt",
        headers=RECEIPT_HEADERS,
        header_row=receipt_row(receipt, supplier_label=supplier.code),
        header_dict=receipt_dict(receipt),
        line_headers=LINE_HEADERS,
        lines=lines,
        line_row=lambda line: receipt_line_row(line, item_label=skus.get(line.item_id)),
        line_dict=receipt_line_dict,
    )


@receipt_group.command("list")
@click.option("--status", type=click.Choice([s.value for s in ReceiptStatus]), default=None)
@click.option("--supplier", "supplier_code", default=None, help="Only this supplier's receipts.")
@LIMIT_OPTION
@click.pass_obj
def receipt_list(app: AppContext, status: str | None, supplier_code: str | None, limit: int) -> int:
    """List receipts newest first."""
    database = app.require_database()
    supplier_id = None
    if supplier_code is not None:
        supplier_id = partner_store.require_by_code(database.read(), supplier_code).id
    found = receiving.list_receipts(
        database.read(),
        status=None if status is None else ReceiptStatus(status),
        supplier_id=supplier_id,
        limit=limit,
    )
    codes = partner_store.codes_by_id(database.read())
    emit_records(
        app,
        found,
        key="receipts",
        headers=RECEIPT_HEADERS,
        row=lambda entry: receipt_row(entry, supplier_label=codes.get(entry.supplier_id)),
        as_dict=receipt_dict,
        empty="no receipts",
    )
    return 0
