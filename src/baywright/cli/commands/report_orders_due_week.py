"""The due-this-week page: open orders the week can still fix.

Its own module because the order reports in :mod:`baywright.cli.commands.report_orders`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import orders_due_week

EMPTY_HEADERS = ("ORDER", "CUSTOMER", "DUE ON", "DAYS LEFT")


@report_group.command("orders-due-week")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def orders_due_week_command(app: AppContext, csv_target: str | None) -> int:
    """Open orders due in the next seven days, the soonest first."""
    found = app.read(orders_due_week.orders_due)
    rows = [[row.number, row.customer, row.due_on, str(row.days_left)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="orders")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "orders": [
                    {
                        "number": row.number,
                        "customer": row.customer,
                        "due_on": row.due_on,
                        "days_left": row.days_left,
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no open order is due this week")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} open orders are due this week")
    return 0
