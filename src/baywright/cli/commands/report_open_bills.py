"""The open-bills page: how many bills each customer still has open.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import open_bills

BILL_HEADERS = ("CUSTOMER", "OPEN BILLS", "OWED", "AVERAGE")


@report_group.command("open-bills")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def open_bills_command(app: AppContext, csv_target: str | None) -> int:
    """How many bills each customer still has open, and what an average one owes."""
    found = app.read(open_bills.by_customer)
    rows = [
        [entry.customer, str(entry.bills), entry.open.format(), entry.average.format()]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=BILL_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": entry.customer,
                        "open_bills": entry.bills,
                        "owed": entry.open.format(),
                        "average": entry.average.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill is open")
        return 0
    emit_line(render_table(BILL_HEADERS, rows))
    most = found[0]
    emit_line(f"{len(found)} customers, the most bills is {most.customer} at {most.bills}")
    return 0
