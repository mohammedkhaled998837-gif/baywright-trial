"""
How long orders wait between being opened and being picked.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, ORDER_LIMIT
from baywright.cli.render.report_tables import wait_table
from baywright.store import pick_lag


@report_group.command("pick-lag")
@ORDER_LIMIT
@CSV_OPTION
@click.pass_obj
def pick_lag_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """How long each order waited to be picked, the longest first."""
    found = app.read(pick_lag.report, limit=limit)
    return wait_table(
        app,
        found,
        csv_target,
        headers=("ORDER", "OPENED", "PICKED", "MINUTES"),
        label="orders",
        fields=("opened_at", "picked_at"),
        timestamps=lambda row: (row.opened_at, row.picked_at),
        empty="no order has been opened yet",
        closing=lambda: (
            f"{len(found.rows)} opened orders, {found.waiting} still waiting to be picked, "
            f"average {found.average} minutes"
        ),
    )
