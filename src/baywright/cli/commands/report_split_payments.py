"""The split-payments page: bills that were paid in more than one payment.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import split_payments

SPLIT_HEADERS = ("CUSTOMER", "BILL", "PARTS", "DAYS", "RECEIVED")


@report_group.command("split-payments")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def split_payments_command(app: AppContext, csv_target: str | None) -> int:
    """Bills that were paid in more than one payment, and how long the paying took."""
    found = app.read(split_payments.bills)
    rows = [
        [row.customer, row.bill, str(row.parts), str(row.days), row.received.format()]
        for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=SPLIT_HEADERS, rows=rows, target=csv_target, label="bills")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "bills": [
                    {
                        "customer": row.customer,
                        "bill": row.bill,
                        "parts": row.parts,
                        "days": row.days,
                        "received": row.received.format(),
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every bill was paid in one payment")
        return 0
    emit_line(render_table(SPLIT_HEADERS, rows))
    top = found[0]
    emit_line(f"{len(found)} bills paid in parts, {top.bill} took {top.parts}")
    return 0
