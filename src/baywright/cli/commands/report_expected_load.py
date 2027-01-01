"""The busy-dock page: days with more deliveries than the dock can take."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import expected_load


@report_group.command("expected-load")
@CSV_OPTION
@click.pass_obj
def expected_load_command(app: AppContext, csv_target: str | None) -> int:
    """Days with three or more deliveries due, which is where receiving becomes a backlog."""
    found = app.read(expected_load.busy_days)
    return emit_report(
        app,
        headers=("EXPECTED ON", "RECEIPTS", "SUPPLIERS"),
        rows=[[row.expected_on, str(row.receipts), row.suppliers] for row in found],
        target=csv_target,
        label="days",
        document=lambda: {
            "count": len(found),
            "days": [
                {
                    "expected_on": row.expected_on,
                    "receipts": row.receipts,
                    "suppliers": row.suppliers,
                }
                for row in found
            ],
        },
        empty="no day has three deliveries due",
        closing=lambda: f"{len(found)} days have three or more deliveries due",
    )
