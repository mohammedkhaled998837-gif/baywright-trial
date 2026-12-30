"""The order-kinds page: how many kinds of item each order asked for.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import order_kind_count

KIND_HEADERS = ("MONTH", "ORDERS", "KINDS", "AVERAGE KINDS")


@report_group.command("order-kinds")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def order_kinds_command(app: AppContext, csv_target: str | None) -> int:
    """How many kinds of item each order asked for, month by month."""
    found = app.read(order_kind_count.by_month)
    rows = [
        [month.month, str(month.orders), str(month.kinds), str(month.average_kinds)]
        for month in found
    ]
    if csv_target is not None:
        return emit_csv(headers=KIND_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": month.month,
                        "orders": month.orders,
                        "kinds": month.kinds,
                        "average_kinds": month.average_kinds,
                    }
                    for month in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no order has been created yet")
        return 0
    emit_line(render_table(KIND_HEADERS, rows))
    top = max(found, key=lambda month: month.average_kinds)
    emit_line(f"{len(found)} months, {top.month} averaged {top.average_kinds} kinds an order")
    return 0
