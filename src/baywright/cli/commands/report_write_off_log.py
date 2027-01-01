"""The write-off log: every unit somebody decided was gone."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import write_off_log


@report_group.command("write-off-log")
@CSV_OPTION
@click.pass_obj
def write_off_log_command(app: AppContext, csv_target: str | None) -> int:
    """Every write-off with the reason somebody gave, newest first."""
    found = app.read(write_off_log.entries)
    return emit_report(
        app,
        headers=("AT", "SKU", "UNITS", "PLACE", "REASON"),
        rows=[[row.at, row.sku, row.quantity.format(), row.place, row.reason] for row in found],
        target=csv_target,
        label="write-offs",
        document=lambda: {
            "count": len(found),
            "write_offs": [
                {
                    "at": row.at,
                    "sku": row.sku,
                    "quantity": row.quantity.format(),
                    "place": row.place,
                    "reason": row.reason,
                }
                for row in found
            ],
        },
        empty="nothing has been written off",
        closing=lambda: f"{len(found)} write-offs",
    )
