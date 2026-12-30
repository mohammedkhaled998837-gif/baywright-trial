"""
The pick short page: open orders that cannot be picked in full.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import pick_short

HEADERS = ("ORDER", "CUSTOMER", "STATUS", "LINES", "SHORT LINES", "MISSING")


@report_group.command("pick-short")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=pick_short.MAX_ROWS,
    show_default=True,
    help="How many orders to look through.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def pick_short_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Every open order whose lines cannot be picked in full, the worst first."""
    found = app.read(pick_short.report, limit=limit)
    rows = [
        [
            order.number,
            order.customer,
            order.status,
            str(order.lines),
            str(order.short_lines),
            order.short.format(),
        ]
        for order in found.shorts
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="orders")
    if app.json_output:
        emit_json(
            {
                "checked": found.checked,
                "short_lines": found.short_lines,
                "short": found.short.format(),
                "orders": [
                    {
                        "number": order.number,
                        "customer": order.customer,
                        "status": order.status,
                        "lines": order.lines,
                        "short_lines": order.short_lines,
                        "missing": order.short.format(),
                    }
                    for order in found.shorts
                ],
            }
        )
        return 0
    if not found.shorts:
        emit_line(f"every one of the {found.checked} open orders can be picked in full")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{len(found.shorts)} orders short on {found.short_lines} lines, "
        f"{found.short.format()} missing"
    )
    return 0
