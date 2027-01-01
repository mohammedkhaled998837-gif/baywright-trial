"""The order-by-month page: how many orders arrived each month."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import order_month


@report_group.command("order-month")
@CSV_OPTION
@click.pass_obj
def order_month_command(app: AppContext, csv_target: str | None) -> int:
    """How many orders arrived each month, and what state most of them ended up in."""
    found = app.read(order_month.by_month)

    def closing() -> str:
        top = found[0]
        return (
            f"{len(found)} months, "
            f"{top.month} took {top.orders} orders, most of them {top.top_status}"
        )

    return emit_report(
        app,
        headers=("MONTH", "ORDERS", "MOST COMMON", "COUNT", "SHARE %"),
        rows=[
            [
                month.month,
                str(month.orders),
                month.top_status,
                str(month.top_count),
                percent(month.top_share_basis_points),
            ]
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
                    "top_status": month.top_status,
                    "top_count": month.top_count,
                    "top_share_basis_points": month.top_share_basis_points,
                }
                for month in found
            ],
        },
        empty="no order has been created yet",
        closing=closing,
    )
