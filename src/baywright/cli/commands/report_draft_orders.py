"""
The orders still sitting in draft.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, ORDER_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import draft_orders


@report_group.command("draft-orders")
@click.option(
    "--as-of", "as_of", default=None, help="Day to count from, YYYY-MM-DD. Default: today."
)
@ORDER_LIMIT
@CSV_OPTION
@click.pass_obj
def draft_orders_command(
    app: AppContext, as_of: str | None, limit: int | None, csv_target: str | None
) -> int:
    """Which orders are still drafts, the oldest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(draft_orders.report, as_of=day, limit=limit)
    return emit_report(
        app,
        headers=("ORDER", "CUSTOMER", "OPENED", "DAYS", "LINES"),
        rows=[
            [row.number, row.customer, row.opened_on.isoformat(), str(row.days), str(row.lines)]
            for row in found.rows
        ],
        target=csv_target,
        label="orders",
        document=lambda: {
            "as_of": found.as_of.isoformat(),
            "lines": found.lines,
            "empty": found.empty,
            "orders": [
                {
                    "number": row.number,
                    "customer": row.customer,
                    "opened_on": row.opened_on.isoformat(),
                    "days": row.days,
                    "lines": row.lines,
                }
                for row in found.rows
            ],
        },
        empty="no order is in draft",
        closing=lambda: (
            f"{len(found.rows)} draft orders holding {found.lines} lines, "
            f"{found.empty} with no lines"
        ),
    )
