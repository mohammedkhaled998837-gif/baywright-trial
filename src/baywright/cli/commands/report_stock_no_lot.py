"""The lot-less-stock page: units on a shelf that belong to no lot."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import stock_no_lot


@report_group.command("stock-no-lot")
@CSV_OPTION
@click.pass_obj
def stock_no_lot_command(app: AppContext, csv_target: str | None) -> int:
    """Units on a shelf that belong to no lot, so nothing about them can be traced."""
    found = app.read(stock_no_lot.rows)
    return emit_report(
        app,
        headers=("SKU", "UNITS", "ROWS"),
        rows=[[row.sku, str(row.units), str(row.places)] for row in found],
        target=csv_target,
        label="items",
        document=lambda: {
            "count": len(found),
            "items": [{"sku": row.sku, "units": row.units, "rows": row.places} for row in found],
        },
        empty="every unit on the shelves belongs to a lot",
        closing=lambda: (
            f"{len(found)} items hold lot-less stock, {found[0].sku} with {found[0].units} units"
        ),
    )
