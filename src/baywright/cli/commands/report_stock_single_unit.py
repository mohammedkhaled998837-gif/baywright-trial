"""The last-unit page: items holding exactly one unit."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import stock_single_unit


@report_group.command("stock-single-unit")
@CSV_OPTION
@click.pass_obj
def stock_single_unit_command(app: AppContext, csv_target: str | None) -> int:
    """Items down to one unit, which fill a slot and can never fill an order."""
    found = app.read(stock_single_unit.items_with_one_unit)
    return emit_report(
        app,
        headers=("SKU", "UNITS", "PLACES"),
        rows=[[row.sku, row.quantity.format(), str(row.places)] for row in found],
        target=csv_target,
        label="stock",
        document=lambda: {
            "count": len(found),
            "stock": [
                {"sku": row.sku, "quantity": row.quantity.format(), "places": row.places}
                for row in found
            ],
        },
        empty="no item is down to one unit",
        closing=lambda: f"{len(found)} items are down to one unit",
    )
