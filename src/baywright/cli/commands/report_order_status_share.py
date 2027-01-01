"""The order-status page: what part of the order book is in each state."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import order_status_share


@report_group.command("order-status-share")
@CSV_OPTION
@click.pass_obj
def order_status_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of the order book is in each state."""
    found = app.read(order_status_share.by_status)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} states, most of the book is {top.status} at {percent(top_share)}%"

    return emit_report(
        app,
        headers=("STATUS", "ORDERS", "SHARE %"),
        rows=[[row.status, str(row.orders), percent(share)] for row, share in found],
        target=csv_target,
        label="states",
        document=lambda: {
            "count": len(found),
            "states": [
                {
                    "status": row.status,
                    "orders": row.orders,
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no order has been created yet",
        closing=closing,
    )
