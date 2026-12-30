"""The order-lines page: how many lines each order carried.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import order_line_count

LINE_HEADERS = ("MONTH", "ORDERS", "LINES", "AVERAGE LINES")


@report_group.command("order-lines")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def order_lines_command(app: AppContext, csv_target: str | None) -> int:
    """How many lines each order carried, month by month."""
    found = app.read(order_line_count.by_month)
    rows = [
        [month.month, str(month.orders), str(month.lines), str(month.average_lines)]
        for month in found
    ]
    if csv_target is not None:
        return emit_csv(headers=LINE_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": month.month,
                        "orders": month.orders,
                        "lines": month.lines,
                        "average_lines": month.average_lines,
                    }
                    for month in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no order has been created yet")
        return 0
    emit_line(render_table(LINE_HEADERS, rows))
    top = max(found, key=lambda month: month.average_lines)
    emit_line(f"{len(found)} months, {top.month} averaged {top.average_lines} lines an order")
    return 0
