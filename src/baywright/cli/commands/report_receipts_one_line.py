"""The one-line-receipts page: deliveries that carried one product."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import receipts_one_line


@report_group.command("receipts-one-line")
@CSV_OPTION
@click.pass_obj
def receipts_one_line_command(app: AppContext, csv_target: str | None) -> int:
    """Posted receipts with one line, which cost a full delivery to take in."""
    found = app.read(receipts_one_line.receipts_with_one_line)
    return emit_report(
        app,
        headers=("RECEIPT", "SUPPLIER", "UNITS", "POSTED ON"),
        rows=[[row.number, row.supplier, row.units.format(), row.posted_on] for row in found],
        target=csv_target,
        label="receipts",
        document=lambda: {
            "count": len(found),
            "receipts": [
                {
                    "number": row.number,
                    "supplier": row.supplier,
                    "units": row.units.format(),
                    "posted_on": row.posted_on,
                }
                for row in found
            ],
        },
        empty="no posted receipt carries a single line",
        closing=lambda: f"{len(found)} posted receipts carry a single line",
    )
