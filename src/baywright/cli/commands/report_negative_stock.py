"""The negative-stock page: items the ledger says are holding less than nothing."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import negative_stock


@report_group.command("negative-stock")
@CSV_OPTION
@click.pass_obj
def negative_stock_command(app: AppContext, csv_target: str | None) -> int:
    """Items the shelf ledger says are holding less than nothing."""
    found = app.read(negative_stock.items_below_zero)
    return emit_report(
        app,
        headers=("SKU", "UNITS", "PLACES"),
        rows=[[row.sku, str(row.units), str(row.places)] for row in found],
        target=csv_target,
        label="items",
        document=lambda: {
            "count": len(found),
            "items": [{"sku": row.sku, "units": row.units, "places": row.places} for row in found],
        },
        empty="no item is holding less than nothing",
        closing=lambda: (
            f"{len(found)} items are negative, {found[0].sku} by {abs(found[0].units)} units"
        ),
    )
