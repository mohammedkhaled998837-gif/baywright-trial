"""The supplier-lines page: how many lines each supplier's receipts carried."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import supplier_lines


@report_group.command("supplier-lines")
@CSV_OPTION
@click.pass_obj
def supplier_lines_command(app: AppContext, csv_target: str | None) -> int:
    """How many lines each supplier's receipts carried, and the average arrival."""
    found = app.read(supplier_lines.by_supplier)
    return emit_report(
        app,
        headers=("SUPPLIER", "RECEIPTS", "LINES", "AVERAGE LINES"),
        rows=[
            [row.supplier, str(row.receipts), str(row.lines), str(row.average_lines)]
            for row in found
        ],
        target=csv_target,
        label="suppliers",
        document=lambda: {
            "count": len(found),
            "suppliers": [
                {
                    "supplier": row.supplier,
                    "receipts": row.receipts,
                    "lines": row.lines,
                    "average_lines": row.average_lines,
                }
                for row in found
            ],
        },
        empty="no receipt has been created yet",
        closing=lambda: (
            f"{len(found)} suppliers, {found[0].supplier} averages {found[0].average_lines} lines"
        ),
    )
