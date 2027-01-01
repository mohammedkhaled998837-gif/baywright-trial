"""The invoice commands: numbered bills built from stored charges.

An invoice is issued, not edited. It collects what the storage and handling runs
already recorded, adds the tax the operator names, and `show` prints it back with
every line, so a customer's question about a figure is answered by the charge
behind it.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.context import AppContext
from baywright.cli.options import PERIOD_END, PERIOD_START
from baywright.cli.render import emit_json, emit_line, emit_records, render_table
from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.errors import InputError
from baywright.ids import IdFactory
from baywright.store import balance, invoice_issue, invoicing, tariff

INVOICE_HEADERS = ("NUMBER", "FROM", "TO", "LINES", "SUBTOTAL", "TAX", "TOTAL", "CURRENCY")
BASIS_POINTS: int = 10_000


def basis_points_of(percent: str) -> int:
    """Turn a percentage an operator types into exact basis points.

    A tax rate is a decimal like 7.25, and money is never kept in a float, so the
    percentage is read as a decimal and scaled by a hundred: 7.25% is 725 basis
    points. Anything outside 0..100 is refused here rather than stored.
    """
    try:
        value = Decimal(percent.strip())
    except InvalidOperation as exc:
        raise InputError("tax percent is not a number", field="tax-percent", value=percent) from exc
    points = int((value * 100).to_integral_value(rounding=ROUND_HALF_UP))
    if not 0 <= points <= BASIS_POINTS:
        raise InputError(
            "tax percent has to be between 0 and 100", field="tax-percent", value=percent
        )
    return points


def invoice_dict(invoice: invoicing.Invoice, *, with_lines: bool = False) -> dict[str, object]:
    """One invoice as a JSON-ready mapping, with or without its lines."""
    payload: dict[str, object] = {
        "number": invoice.number,
        "customer": invoice.customer_code,
        "due_on": invoice.due_on,
        "period_start": invoice.period_start.isoformat(),
        "period_end": invoice.period_end.isoformat(),
        "subtotal": invoice.subtotal.format(),
        "tax_basis_points": invoice.tax_basis_points,
        "tax": invoice.tax.format(),
        "total": invoice.total.format(),
        "currency": invoice.currency,
        "count": invoice.line_count,
    }
    if with_lines:
        payload["lines"] = [
            {
                "source": line.source,
                "source_id": line.source_id,
                "amount": line.amount.format(),
            }
            for line in invoice.lines
        ]
    return payload


def invoice_row(invoice: invoicing.Invoice) -> list[str]:
    """One invoice as a table row, with its subtotal and the tax on it."""
    return [
        invoice.number,
        invoice.period_start.isoformat(),
        invoice.period_end.isoformat(),
        str(invoice.line_count),
        invoice.subtotal.format(),
        invoice.tax.format(),
        invoice.total.format(),
        invoice.currency,
    ]


def _issue(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    number: str,
    period_start: str,
    period_end: str,
    tax_basis_points: int,
    customer: str,
    supplement: bool,
) -> invoicing.Invoice:
    """Issue the invoice for this period at this tax rate."""
    return invoice_issue.issue(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        number=number,
        period_start=day_from_text(period_start, field="from"),
        period_end=day_from_text(period_end, field="to"),
        tax_basis_points=tax_basis_points,
        customer=customer,
        supplement=supplement,
    )


@click.group("invoice")
def invoice_group() -> None:
    """Invoices for priced storage and handling."""


@invoice_group.command("issue")
@click.option("--number", required=True, help="Invoice number, for example INV-1.")
@click.option("--customer", required=True, help="Partner code the bill is addressed to.")
@PERIOD_START
@PERIOD_END
@click.option(
    "--tax-percent",
    "tax_percent",
    default="0",
    help="Tax on the charges, as a percentage, for example 7.25. Default: 0.",
)
@click.option(
    "--supplement", is_flag=True, help="Bill only additional charges for an invoiced period."
)
@click.pass_obj
def issue_command(
    app: AppContext,
    number: str,
    period_start: str,
    period_end: str,
    tax_percent: str,
    customer: str,
    supplement: bool,
) -> int:
    """Issue one invoice for a period that has already been priced."""
    invoice = app.write(
        _issue,
        number=number,
        period_start=period_start,
        period_end=period_end,
        tax_basis_points=basis_points_of(tax_percent),
        customer=customer,
        supplement=supplement,
    )
    warnings = tariff.not_run(
        app.require_database().read(), invoice.period_start, invoice.period_end
    )
    if app.json_output:
        emit_json({**invoice_dict(invoice, with_lines=True), "warnings": warnings})
        return 0
    for warning in warnings:
        emit_line(f"{warning}. Bill later charges with invoice issue --supplement")
    emit_line(
        f"invoice {invoice.number} for {invoice.customer_code} issued for "
        f"{invoice.period_start.isoformat()}.."
        f"{invoice.period_end.isoformat()}: {len(invoice.lines)} lines, "
        f"subtotal {invoice.subtotal.format()}, tax {invoice.tax.format()}, "
        f"total {invoice.total.format()} {invoice.currency}"
    )
    return 0


@invoice_group.command("show")
@click.argument("number")
@click.pass_obj
def show_command(app: AppContext, number: str) -> int:
    """Show one invoice with the charges it includes and what it still owes."""
    database = app.require_database()
    invoice = invoicing.require_by_number(database.read(), number)
    amounts = balance.amounts(database.read(), invoice)
    paid, credited, given_up = amounts.paid, amounts.credited, amounts.written_off
    open_amount = amounts.open
    service = balance.taxable(database.read(), invoice)
    held = amounts.held_money
    details = [invoicing.line_details(database.read(), line) for line in invoice.lines]
    if app.json_output:
        emit_json(
            {
                **invoice_dict(invoice),
                "lines": [
                    {
                        "source": line.source,
                        "source_id": line.source_id,
                        "amount": line.amount.format(),
                        **detail,
                    }
                    for line, detail in zip(invoice.lines, details, strict=True)
                ],
                "paid": paid.format(),
                "adjustments": amounts.adjustments.format(),
                "held_money": held.format(),
                "net": service.net.format(),
                "net_tax": service.tax.format(),
                "net_total": service.gross.format(),
                "credited": credited.format(),
                "written_off": given_up.format(),
                "outstanding": open_amount.format(),
            }
        )
        return 0
    rows = [
        [
            line.source,
            line.source_id,
            detail.get("item", ""),
            detail.get("place", ""),
            f"{detail['from']} to {detail['to']}"
            if "from" in detail
            else detail.get("document", ""),
            detail.get("days", ""),
            detail.get("quantity_days", ""),
            detail.get("rate", ""),
            line.amount.format(),
            detail.get("current", ""),
            invoice.currency,
        ]
        for line, detail in zip(invoice.lines, details, strict=True)
    ]
    emit_line(
        render_table(
            [
                "SOURCE",
                "CHARGE",
                "ITEM",
                "PLACE",
                "PERIOD OR DOCUMENT",
                "DAYS",
                "UNIT-DAYS",
                "RATE",
                "ISSUED",
                "CURRENT",
                "CURRENCY",
            ],
            rows,
        )
    )
    if invoice.voided_at is not None:
        emit_line(
            f"invoice {invoice.number} is void since {invoice.voided_at}: {invoice.void_reason}"
        )
        return 0
    if amounts.adjustments.cents:
        emit_line(f"other adjustments {amounts.adjustments.format()} {invoice.currency}")
    if held.cents:
        emit_line(f"held money {held.format()} {invoice.currency}")
    if credited.cents or service.gross != invoice.total:
        emit_line(f"net service {service.net.format()}, tax {service.tax.format()}")
    if invoice.disputed_at is not None:
        emit_line(
            f"invoice {invoice.number} is disputed since {invoice.disputed_at}: "
            f"{invoice.dispute_reason}"
        )
    emit_line(
        f"invoice {invoice.number} subtotal {invoice.subtotal.format()}, "
        f"tax {invoice.tax.format()}, total {invoice.total.format()} {invoice.currency}, "
        f"due {invoice.due_on or 'on issue'}, "
        f"paid {paid.format()}, credited {credited.format()}, "
        f"written off {given_up.format()}, open {open_amount.format()}"
    )
    return 0


@invoice_group.command("list")
@click.option("--open", "only_open", is_flag=True, help="Only invoices that still owe money.")
@click.option("--customer", default=None, help="Only this partner's invoices.")
@click.pass_obj
def list_command(app: AppContext, only_open: bool, customer: str | None) -> int:
    """List the invoices issued, newest period first."""
    database = app.require_database()
    found = invoicing.list_invoices(database.read())
    if customer is not None:
        found = [invoice for invoice in found if invoice.customer_code == customer]
    # What is still open belongs on the list: a bill with its total but not its balance
    # is a number a person has to go and look up somewhere else.
    rows = [(invoice, balance.amounts(database.read(), invoice)) for invoice in found]
    if only_open:
        rows = [pair for pair in rows if pair[1].open.cents]
    held = any(amounts.held_money.cents for _, amounts in rows)
    emit_records(
        app,
        rows,
        key="invoices",
        headers=(*INVOICE_HEADERS, "OPEN") + (("HELD",) if held else ()),
        row=lambda pair: (
            [*invoice_row(pair[0]), pair[1].open.format()]
            + ([pair[1].held_money.format()] if held else [])
        ),
        as_dict=lambda pair: {
            **invoice_dict(pair[0]),
            "open": pair[1].open.format(),
            "held_money": pair[1].held_money.format(),
        },
        empty="no invoices",
    )
    return 0
