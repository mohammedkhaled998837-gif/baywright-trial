"""The overpaid-bills page: bills that were paid more than they came to.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import overpaid_bills

OVER_HEADERS = ("CUSTOMER", "BILL", "TOTAL", "RECEIVED", "EXCESS")


@report_group.command("overpaid-bills")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def overpaid_bills_command(app: AppContext, csv_target: str | None) -> int:
    """Bills that were paid more than they came to, which is money owed back."""
    found = app.read(overpaid_bills.bills)
    rows = [
        [
            row.customer,
            row.bill,
            row.total.format(),
            row.received.format(),
            row.excess.format(),
        ]
        for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=OVER_HEADERS, rows=rows, target=csv_target, label="bills")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "bills": [
                    {
                        "customer": row.customer,
                        "bill": row.bill,
                        "total": row.total.format(),
                        "received": row.received.format(),
                        "excess": row.excess.format(),
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill was paid more than it came to")
        return 0
    emit_line(render_table(OVER_HEADERS, rows))
    total = app.read(overpaid_bills.money)
    emit_line(f"{len(found)} bills overpaid, {total.format()} owed back")
    return 0
