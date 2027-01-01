"""The empty-orders page: orders opened with nothing on them."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import orders_no_lines


@report_group.command("orders-no-lines")
@CSV_OPTION
@click.pass_obj
def orders_no_lines_command(app: AppContext, csv_target: str | None) -> int:
    """Orders that carry nothing, which is work that does not exist."""
    found = app.read(orders_no_lines.orders_without_lines)
    return emit_report(
        app,
        headers=("ORDER", "STATUS", "CREATED AT"),
        rows=[[row.number, row.status, row.created_at] for row in found],
        target=csv_target,
        label="orders",
        document=lambda: {
            "count": len(found),
            "orders": [
                {"number": row.number, "status": row.status, "created_at": row.created_at}
                for row in found
            ],
        },
        empty="every order carries something",
        closing=lambda: f"{len(found)} orders carry nothing",
    )
