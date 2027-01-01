"""
How long picked orders wait before they are packed.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, ORDER_LIMIT
from baywright.cli.render.report_tables import wait_table
from baywright.store import pack_lag


@report_group.command("pack-lag")
@ORDER_LIMIT
@CSV_OPTION
@click.pass_obj
def pack_lag_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """How long each picked order waited to be packed, the longest first."""
    found = app.read(pack_lag.report, limit=limit)
    return wait_table(
        app,
        found,
        csv_target,
        headers=("ORDER", "PICKED", "PACKED", "MINUTES"),
        label="orders",
        fields=("picked_at", "packed_at"),
        timestamps=lambda row: (row.picked_at, row.packed_at),
        empty="no order has been picked yet",
        closing=lambda: (
            f"{len(found.rows)} picked orders, {found.waiting} still waiting to be packed, "
            f"average {found.average} minutes"
        ),
    )
