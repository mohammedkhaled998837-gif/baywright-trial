"""The transfer log: stock that moved inside the building."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import transfer_log


@report_group.command("transfer-log")
@CSV_OPTION
@click.pass_obj
def transfer_log_command(app: AppContext, csv_target: str | None) -> int:
    """Every transfer between two locations, newest first."""
    found = app.read(transfer_log.entries)
    return emit_report(
        app,
        headers=("AT", "SKU", "UNITS", "FROM", "TO", "NOTE"),
        rows=[
            [row.at, row.sku, row.quantity.format(), row.source, row.target, row.note]
            for row in found
        ],
        target=csv_target,
        label="transfers",
        document=lambda: {
            "count": len(found),
            "transfers": [
                {
                    "at": row.at,
                    "sku": row.sku,
                    "quantity": row.quantity.format(),
                    "from": row.source,
                    "to": row.target,
                    "note": row.note,
                }
                for row in found
            ],
        },
        empty="nothing has been transferred",
        closing=lambda: f"{len(found)} transfers",
    )
