"""The payment-pace page: how long each customer takes to pay a bill.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import payment_pace

CUSTOMER_HEADERS = ("CUSTOMER", "PAYMENTS", "AVERAGE DAYS", "WORST DAYS", "PAID")
PAYMENT_HEADERS = ("INVOICE", "CUSTOMER", "ISSUED", "PAID", "DAYS", "AMOUNT")


@report_group.command("payment-pace")
@click.option(
    "--by-payment",
    "by_payment",
    is_flag=True,
    help="One line per payment instead of one line per customer.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def payment_pace_command(app: AppContext, by_payment: bool, csv_target: str | None) -> int:
    """How many days each customer took between the bill going out and the money arriving."""
    if by_payment:
        return _by_payment(app, csv_target)
    found = app.read(payment_pace.by_customer)
    rows = [
        [
            entry.customer,
            str(entry.payments),
            str(entry.days),
            str(entry.worst_days),
            entry.amount.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=CUSTOMER_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": entry.customer,
                        "payments": entry.payments,
                        "average_days": entry.days,
                        "worst_days": entry.worst_days,
                        "paid": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no payment has been received yet")
        return 0
    emit_line(render_table(CUSTOMER_HEADERS, rows))
    slowest = found[0]
    emit_line(f"{len(found)} customers, the slowest is {slowest.customer} at {slowest.days} days")
    return 0


def _by_payment(app: AppContext, csv_target: str | None) -> int:
    """The same money, one line per payment, the slowest first."""
    found = app.read(payment_pace.payments)
    rows = [
        [
            entry.invoice,
            entry.customer,
            entry.issued_on.isoformat(),
            entry.paid_on.isoformat(),
            str(entry.days),
            entry.amount.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=PAYMENT_HEADERS, rows=rows, target=csv_target, label="payments")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "payments": [
                    {
                        "invoice": entry.invoice,
                        "customer": entry.customer,
                        "issued": entry.issued_on.isoformat(),
                        "paid": entry.paid_on.isoformat(),
                        "days": entry.days,
                        "amount": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no payment has been received yet")
        return 0
    emit_line(render_table(PAYMENT_HEADERS, rows))
    total = sum(entry.amount.cents for entry in found)
    emit_line(f"{len(found)} payments, {_money(total)} received")
    return 0


def _money(cents: int) -> str:
    """Render a raw cents total the way every money column on this page is written."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"
