"""The order-lines page: how many lines each order carried."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import order_line_count


@report_group.command("order-lines")
@CSV_OPTION
@click.pass_obj
def order_lines_command(app: AppContext, csv_target: str | None) -> int:
    """How many lines each order carried, month by month."""
    found = app.read(order_line_count.by_month)

    def closing() -> str:
        top = max(found, key=lambda month: month.average_lines)
        return f"{len(found)} months, {top.month} averaged {top.average_lines} lines an order"

    return emit_report(
        app,
        headers=("MONTH", "ORDERS", "LINES", "AVERAGE LINES"),
        rows=[
            [month.month, str(month.orders), str(month.lines), str(month.average_lines)]
            for month in found
        ],
        target=csv_target,
        label="months",
        document=lambda: {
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
        },
        empty="no order has been created yet",
        closing=closing,
    )
