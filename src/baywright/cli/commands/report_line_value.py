"""The line-value page: what an average bill line is worth.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import line_value

VALUE_HEADERS = ("MONTH", "SOURCE", "LINES", "CHARGED", "AVERAGE")


@report_group.command("line-value")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def line_value_command(app: AppContext, csv_target: str | None) -> int:
    """What an average bill line is worth, by source and by month."""
    found = app.read(line_value.by_source)
    rows = [
        [row.month, row.source, str(row.lines), row.amount.format(), row.average.format()]
        for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=VALUE_HEADERS, rows=rows, target=csv_target, label="sources")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "sources": [
                    {
                        "month": row.month,
                        "source": row.source,
                        "lines": row.lines,
                        "charged": row.amount.format(),
                        "average": row.average.format(),
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(VALUE_HEADERS, rows))
    top = max(found, key=lambda row: row.average.cents)
    emit_line(f"{len(found)} rows, {top.source} lines are worth {top.average.format()} on average")
    return 0
