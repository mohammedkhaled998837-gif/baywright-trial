"""The write-off reasons: what the stock was written off for."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import write_off_reasons


@report_group.command("write-off-reasons")
@CSV_OPTION
@click.pass_obj
def write_off_reasons_command(app: AppContext, csv_target: str | None) -> int:
    """Write-offs added up by reason, which is where a pattern shows."""
    found = app.read(write_off_reasons.by_reason)
    return emit_report(
        app,
        headers=("REASON", "WRITE-OFFS", "UNITS"),
        rows=[[row.reason, str(row.write_offs), row.quantity.format()] for row in found],
        target=csv_target,
        label="reasons",
        document=lambda: {
            "count": len(found),
            "reasons": [
                {
                    "reason": row.reason,
                    "write_offs": row.write_offs,
                    "quantity": row.quantity.format(),
                }
                for row in found
            ],
        },
        empty="nothing has been written off",
        closing=lambda: f"{len(found)} reasons the stock went",
    )
