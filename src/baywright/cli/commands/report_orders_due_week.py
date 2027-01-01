"""The due-this-week page: open orders the week can still fix."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import orders_due_week


@report_group.command("orders-due-week")
@CSV_OPTION
@click.pass_obj
def orders_due_week_command(app: AppContext, csv_target: str | None) -> int:
    """Open orders due in the next seven days, the soonest first."""
    found = app.read(orders_due_week.orders_due)
    return emit_report(
        app,
        headers=("ORDER", "CUSTOMER", "DUE ON", "DAYS LEFT"),
        rows=[[row.number, row.customer, row.due_on, str(row.days_left)] for row in found],
        target=csv_target,
        label="orders",
        document=lambda: {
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
        },
        empty="no open order is due this week",
        closing=lambda: f"{len(found)} open orders are due this week",
    )
