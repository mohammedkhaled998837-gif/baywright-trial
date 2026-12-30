"""The period-length page: how many days each customer's bills cover.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import period_length

LENGTH_HEADERS = ("CUSTOMER", "BILLS", "DAYS", "AVERAGE DAYS", "LONGEST")


@report_group.command("period-length")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def period_length_command(app: AppContext, csv_target: str | None) -> int:
    """How many days each customer's bills cover, and how long the longest one was."""
    found = app.read(period_length.by_customer)
    rows = [
        [
            row.customer,
            str(row.bills),
            str(row.total_days),
            str(row.average_days),
            str(row.longest),
        ]
        for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=LENGTH_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": row.customer,
                        "bills": row.bills,
                        "days": row.total_days,
                        "average_days": row.average_days,
                        "longest": row.longest,
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(LENGTH_HEADERS, rows))
    top = found[0]
    emit_line(f"{len(found)} customers, {top.customer} averages {top.average_days} days a bill")
    return 0
