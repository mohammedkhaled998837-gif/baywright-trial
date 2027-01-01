"""
How long packed orders wait before they leave.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, ORDER_LIMIT
from baywright.cli.render.report_tables import wait_table
from baywright.store import ship_lag


@report_group.command("ship-lag")
@ORDER_LIMIT
@CSV_OPTION
@click.pass_obj
def ship_lag_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """How long each packed order waited to leave, the longest first."""
    found = app.read(ship_lag.report, limit=limit)
    return wait_table(
        app,
        found,
        csv_target,
        headers=("ORDER", "PACKED", "SHIPPED", "MINUTES"),
        label="orders",
        fields=("packed_at", "shipped_at"),
        timestamps=lambda row: (row.packed_at, row.shipped_at),
        empty="no order has been packed yet",
        closing=lambda: (
            f"{len(found.rows)} packed orders, {found.waiting} still waiting to leave, "
            f"average {found.average} minutes"
        ),
    )
