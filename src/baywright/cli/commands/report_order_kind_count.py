"""The order-kinds page: how many kinds of item each order asked for."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import order_kind_count


@report_group.command("order-kinds")
@CSV_OPTION
@click.pass_obj
def order_kinds_command(app: AppContext, csv_target: str | None) -> int:
    """How many kinds of item each order asked for, month by month."""
    found = app.read(order_kind_count.by_month)

    def closing() -> str:
        top = max(found, key=lambda month: month.average_kinds)
        return f"{len(found)} months, {top.month} averaged {top.average_kinds} kinds an order"

    return emit_report(
        app,
        headers=("MONTH", "ORDERS", "KINDS", "AVERAGE KINDS"),
        rows=[
            [month.month, str(month.orders), str(month.kinds), str(month.average_kinds)]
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
                    "kinds": month.kinds,
                    "average_kinds": month.average_kinds,
                }
                for month in found
            ],
        },
        empty="no order has been created yet",
        closing=closing,
    )
