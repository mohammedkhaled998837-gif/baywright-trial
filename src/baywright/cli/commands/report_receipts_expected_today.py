"""Today's dock plan: the deliveries expected today."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import receipts_expected_today


@report_group.command("receipts-expected-today")
@CSV_OPTION
@click.pass_obj
def receipts_expected_today_command(app: AppContext, csv_target: str | None) -> int:
    """Deliveries expected today, which is the dock plan a receiver can act on."""
    found = app.read(receipts_expected_today.due_today)
    return emit_report(
        app,
        headers=("SUPPLIER", "RECEIPT"),
        rows=[[row.supplier, row.number] for row in found],
        target=csv_target,
        label="receipts",
        document=lambda: {
            "count": len(found),
            "receipts": [{"number": row.number, "supplier": row.supplier} for row in found],
        },
        empty="nothing is expected today",
        closing=lambda: f"{len(found)} deliveries are expected today",
    )
