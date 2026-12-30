"""The lateness page: how late the money arrives against the day it was due.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import payment_late

PAYMENT_HEADERS = ("INVOICE", "CUSTOMER", "DUE", "PAID", "DAYS LATE", "AMOUNT")
CUSTOMER_HEADERS = ("CUSTOMER", "PAYMENTS", "AVERAGE DAYS LATE", "WORST DAYS LATE")


@report_group.command("payment-late")
@click.option(
    "--by-customer",
    "by_customer",
    is_flag=True,
    help="One line per customer instead of one line per payment.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def payment_late_command(app: AppContext, by_customer: bool, csv_target: str | None) -> int:
    """How many days after its due day each payment arrived."""
    if by_customer:
        return _by_customer(app, csv_target)
    found = app.read(payment_late.payments)
    rows = [
        [
            entry.invoice,
            entry.customer,
            entry.due_on.isoformat(),
            entry.paid_on.isoformat(),
            str(entry.days_late),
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
                        "due": entry.due_on.isoformat(),
                        "paid": entry.paid_on.isoformat(),
                        "days_late": entry.days_late,
                        "amount": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no payment has been received against a dated bill")
        return 0
    emit_line(render_table(PAYMENT_HEADERS, rows))
    latest = found[0]
    emit_line(f"{len(found)} payments, the latest was {latest.invoice} at {latest.days_late} days")
    return 0


def _by_customer(app: AppContext, csv_target: str | None) -> int:
    """The same payments per customer, the latest average first."""
    found = app.read(payment_late.by_customer)
    rows = [
        [entry.customer, str(entry.payments), str(entry.days), str(entry.worst_days)]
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
                        "average_days_late": entry.days,
                        "worst_days_late": entry.worst_days,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no payment has been received against a dated bill")
        return 0
    emit_line(render_table(CUSTOMER_HEADERS, rows))
    latest = found[0]
    emit_line(f"{len(found)} customers, the latest average is {latest.customer} at {latest.days}")
    return 0
