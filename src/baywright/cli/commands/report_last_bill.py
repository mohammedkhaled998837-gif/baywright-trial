"""The last-bill page: how long each customer has gone without being billed.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import last_bill

SILENCE_HEADERS = ("CUSTOMER", "LAST BILLED", "DAYS BEHIND")


@report_group.command("last-bill")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def last_bill_command(app: AppContext, csv_target: str | None) -> int:
    """How long each customer has gone without a bill, measured against the newest bill."""
    found = app.read(last_bill.by_customer)
    rows = [[row.customer, row.last_billed.isoformat(), str(row.days_behind)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=SILENCE_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": row.customer,
                        "last_billed": row.last_billed.isoformat(),
                        "days_behind": row.days_behind,
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(SILENCE_HEADERS, rows))
    top = found[0]
    emit_line(f"{len(found)} customers, {top.customer} is {top.days_behind} days behind")
    return 0
