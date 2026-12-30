"""The payment-size page: how a customer pays, in how many pieces.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import payment_size

SIZE_HEADERS = ("CUSTOMER", "PAYMENTS", "BILLS", "PAID", "AVERAGE", "PER BILL")


@report_group.command("payment-size")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def payment_size_command(app: AppContext, csv_target: str | None) -> int:
    """How many payments each customer's bills took, and what each payment was worth."""
    found = app.read(payment_size.by_customer)
    rows = [
        [
            entry.customer,
            str(entry.payments),
            str(entry.bills),
            entry.paid.format(),
            entry.average.format(),
            str(entry.per_bill),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=SIZE_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": entry.customer,
                        "payments": entry.payments,
                        "bills": entry.bills,
                        "paid": entry.paid.format(),
                        "average": entry.average.format(),
                        "per_bill": entry.per_bill,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no payment has been received yet")
        return 0
    emit_line(render_table(SIZE_HEADERS, rows))
    most = found[0]
    emit_line(
        f"{len(found)} customers, the most pieces is {most.customer} at {most.per_bill} a bill"
    )
    return 0
