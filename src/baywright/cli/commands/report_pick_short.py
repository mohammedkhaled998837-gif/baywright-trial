"""
The pick short page: open orders that cannot be picked in full.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, ORDER_SCAN_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import pick_short


@report_group.command("pick-short")
@ORDER_SCAN_LIMIT
@CSV_OPTION
@click.pass_obj
def pick_short_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Every open order whose lines cannot be picked in full, the worst first."""
    found = app.read(pick_short.report, limit=limit)
    return emit_report(
        app,
        headers=("ORDER", "CUSTOMER", "STATUS", "LINES", "SHORT LINES", "MISSING"),
        rows=[
            [
                order.number,
                order.customer,
                order.status,
                str(order.lines),
                str(order.short_lines),
                order.short.format(),
            ]
            for order in found.shorts
        ],
        target=csv_target,
        label="orders",
        document=lambda: {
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
        },
        empty=f"every one of the {found.checked} open orders can be picked in full",
        closing=lambda: (
            f"{len(found.shorts)} orders short on {found.short_lines} lines, "
            f"{found.short.format()} missing"
        ),
    )
