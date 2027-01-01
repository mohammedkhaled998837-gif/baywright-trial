"""The order-notice page: how much notice each order gave."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import order_lead


@report_group.command("order-lead")
@CSV_OPTION
@click.pass_obj
def order_lead_command(app: AppContext, csv_target: str | None) -> int:
    """How much notice each order gave between being placed and the day it was asked for."""
    found = app.read(order_lead.bands)

    def closing() -> str:
        short = app.read(order_lead.short_notice)
        return f"{len(found)} bands, {short} orders were asked for within a day"

    return emit_report(
        app,
        headers=("NOTICE", "ORDERS", "SHARE %"),
        rows=[[row.band, str(row.orders), percent(share)] for row, share in found],
        target=csv_target,
        label="bands",
        document=lambda: {
            "count": len(found),
            "bands": [
                {
                    "band": row.band,
                    "orders": row.orders,
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no order has been asked for a day yet",
        closing=closing,
    )
