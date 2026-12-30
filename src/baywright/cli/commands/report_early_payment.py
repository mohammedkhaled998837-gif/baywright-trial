"""The early-payment page: who pays before the day they were asked for.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import early_payment

PAYMENT_HEADERS = ("INVOICE", "CUSTOMER", "DUE", "PAID", "DAYS EARLY", "AMOUNT")
CUSTOMER_HEADERS = ("CUSTOMER", "PAYMENTS", "AVERAGE DAYS EARLY", "AMOUNT")


@report_group.command("early-payment")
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
def early_payment_command(app: AppContext, by_customer: bool, csv_target: str | None) -> int:
    """Which payments arrived before the day they were due."""
    if by_customer:
        return _by_customer(app, csv_target)
    found = app.read(early_payment.payments)
    rows = [
        [
            entry.invoice,
            entry.customer,
            entry.due_on.isoformat(),
            entry.paid_on.isoformat(),
            str(entry.days_early),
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
                        "days_early": entry.days_early,
                        "amount": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no payment has arrived before its due day")
        return 0
    emit_line(render_table(PAYMENT_HEADERS, rows))
    earliest = found[0]
    emit_line(
        f"{len(found)} early payments, the earliest {earliest.invoice} at "
        f"{earliest.days_early} days"
    )
    return 0


def _by_customer(app: AppContext, csv_target: str | None) -> int:
    """The same payments per customer, the earliest average first."""
    found = app.read(early_payment.by_customer)
    rows = [
        [entry.customer, str(entry.payments), str(entry.days), entry.amount.format()]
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
                        "average_days_early": entry.days,
                        "amount": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no payment has arrived before its due day")
        return 0
    emit_line(render_table(CUSTOMER_HEADERS, rows))
    earliest = found[0]
    emit_line(
        f"{len(found)} customers pay early, the earliest {earliest.customer} by {earliest.days}"
    )
    return 0
