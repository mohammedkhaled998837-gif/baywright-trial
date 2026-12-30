"""The order-by-month page: how many orders arrived each month.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import order_month

ORDER_HEADERS = ("MONTH", "ORDERS", "MOST COMMON", "COUNT", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("order-month")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def order_month_command(app: AppContext, csv_target: str | None) -> int:
    """How many orders arrived each month, and what state most of them ended up in."""
    found = app.read(order_month.by_month)
    rows = [
        [
            month.month,
            str(month.orders),
            month.top_status,
            str(month.top_count),
            _percent(month.top_share_basis_points),
        ]
        for month in found
    ]
    if csv_target is not None:
        return emit_csv(headers=ORDER_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found:
        emit_line("no order has been created yet")
        return 0
    emit_line(render_table(ORDER_HEADERS, rows))
    top = found[0]
    emit_line(
        f"{len(found)} months, {top.month} took {top.orders} orders, most of them {top.top_status}"
    )
    return 0
