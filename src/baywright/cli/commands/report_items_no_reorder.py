"""The no-reorder-point page: stocked items nobody set a reorder point for."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import items_no_reorder


@report_group.command("items-no-reorder")
@CSV_OPTION
@click.pass_obj
def items_no_reorder_command(app: AppContext, csv_target: str | None) -> int:
    """Items holding stock that nobody set a reorder point for."""
    found = app.read(items_no_reorder.stocked_items)
    return emit_report(
        app,
        headers=("SKU", "UNITS"),
        rows=[[row.sku, str(row.units)] for row in found],
        target=csv_target,
        label="items",
        document=lambda: {
            "count": len(found),
            "items": [{"sku": row.sku, "units": row.units} for row in found],
        },
        empty="every stocked item has a reorder point",
        closing=lambda: (
            f"{len(found)} stocked items have no reorder point, "
            f"{found[0].sku} holds {found[0].units}"
        ),
    )
