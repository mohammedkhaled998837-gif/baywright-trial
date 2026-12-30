"""The due-gap page: how many days each customer actually gets to pay.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import bill_due_gap

GAP_HEADERS = ("CUSTOMER", "BILLS", "AVERAGE DAYS", "SHORTEST")


@report_group.command("bill-due-gap")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def bill_due_gap_command(app: AppContext, csv_target: str | None) -> int:
    """How many days each customer actually gets between the period ending and the day they owe."""
    found = app.read(bill_due_gap.by_customer)
    rows = [
        [row.customer, str(row.bills), str(row.average_days), str(row.shortest)] for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=GAP_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": row.customer,
                        "bills": row.bills,
                        "average_days": row.average_days,
                        "shortest": row.shortest,
                    }
                    for row in found
                ],
                "without_due_day": app.read(bill_due_gap.without_due_day),
            }
        )
        return 0
    if not found:
        emit_line("no bill has been given a day it falls due")
        return 0
    emit_line(render_table(GAP_HEADERS, rows))
    top = found[0]
    missing = app.read(bill_due_gap.without_due_day)
    emit_line(
        f"{len(found)} customers, {top.customer} gets {top.average_days} days, "
        f"{missing} bills have no due day"
    )
    return 0
