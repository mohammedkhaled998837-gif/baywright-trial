"""The empty-receipts page: receipts booked in with nothing on them."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import receipts_no_lines


@report_group.command("receipts-no-lines")
@CSV_OPTION
@click.pass_obj
def receipts_no_lines_command(app: AppContext, csv_target: str | None) -> int:
    """Posted receipts that carry nothing, which is a truck nobody recorded."""
    found = app.read(receipts_no_lines.receipts)
    return emit_report(
        app,
        headers=("RECEIPT", "SUPPLIER", "POSTED AT"),
        rows=[[row.number, row.supplier, row.posted_at] for row in found],
        target=csv_target,
        label="receipts",
        document=lambda: {
            "count": len(found),
            "receipts": [
                {
                    "number": row.number,
                    "supplier": row.supplier,
                    "posted_at": row.posted_at,
                }
                for row in found
            ],
        },
        empty="every posted receipt carries something",
        closing=lambda: f"{len(found)} posted receipts carry nothing",
    )
