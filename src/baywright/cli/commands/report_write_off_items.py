"""The write-off items: which products keep going to waste."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import write_off_items


@report_group.command("write-off-items")
@CSV_OPTION
@click.pass_obj
def write_off_items_command(app: AppContext, csv_target: str | None) -> int:
    """Write-offs added up by item, which is where a product keeps failing."""
    found = app.read(write_off_items.by_item)
    return emit_report(
        app,
        headers=("SKU", "WRITE-OFFS", "UNITS"),
        rows=[[row.sku, str(row.write_offs), row.quantity.format()] for row in found],
        target=csv_target,
        label="items",
        document=lambda: {
            "count": len(found),
            "items": [
                {
                    "sku": row.sku,
                    "write_offs": row.write_offs,
                    "quantity": row.quantity.format(),
                }
                for row in found
            ],
        },
        empty="nothing has been written off",
        closing=lambda: f"{len(found)} items have been written off",
    )
