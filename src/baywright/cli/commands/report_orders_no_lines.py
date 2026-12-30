"""The empty-orders page: orders opened with nothing on them.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import orders_no_lines

EMPTY_HEADERS = ("ORDER", "STATUS", "CREATED AT")


@report_group.command("orders-no-lines")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def orders_no_lines_command(app: AppContext, csv_target: str | None) -> int:
    """Orders that carry nothing, which is work that does not exist."""
    found = app.read(orders_no_lines.orders_without_lines)
    rows = [[row.number, row.status, row.created_at] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="orders")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "orders": [
                    {"number": row.number, "status": row.status, "created_at": row.created_at}
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every order carries something")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} orders carry nothing")
    return 0
