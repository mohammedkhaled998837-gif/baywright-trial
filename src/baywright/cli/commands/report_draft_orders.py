"""
The orders still sitting in draft.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import draft_orders

HEADERS = ("ORDER", "CUSTOMER", "OPENED", "DAYS", "LINES")


@report_group.command("draft-orders")
@click.option(
    "--as-of", "as_of", default=None, help="Day to count from, YYYY-MM-DD. Default: today."
)
@click.option(
    "--limit",
    "limit",
    type=int,
    default=draft_orders.MAX_ROWS,
    show_default=True,
    help="How many orders to read.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def draft_orders_command(
    app: AppContext, as_of: str | None, limit: int, csv_target: str | None
) -> int:
    """Which orders are still drafts, the oldest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(draft_orders.report, as_of=day, limit=limit)
    rows = [
        [row.number, row.customer, row.opened_on.isoformat(), str(row.days), str(row.lines)]
        for row in found.rows
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="orders")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found.rows:
        emit_line("no order is in draft")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{len(found.rows)} draft orders holding {found.lines} lines, {found.empty} with no lines"
    )
    return 0
