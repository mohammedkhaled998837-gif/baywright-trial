"""The line-density page: how much detail a bill carries.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import line_density

DENSITY_HEADERS = ("CUSTOMER", "BILLS", "LINES", "CHARGED", "PER LINE")


@report_group.command("line-density")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def line_density_command(app: AppContext, csv_target: str | None) -> int:
    """How many lines sit behind each customer's bills, and what a line is worth."""
    found = app.read(line_density.by_customer)
    rows = [
        [
            entry.customer,
            str(entry.bills),
            str(entry.lines),
            entry.charged.format(),
            entry.per_line.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=DENSITY_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": entry.customer,
                        "bills": entry.bills,
                        "lines": entry.lines,
                        "charged": entry.charged.format(),
                        "per_line": entry.per_line.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(DENSITY_HEADERS, rows))
    densest = found[0]
    emit_line(
        f"{len(found)} customers, the most lines is {densest.customer} at {densest.lines} "
        f"({densest.per_line.format()} each)"
    )
    return 0
