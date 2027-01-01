"""The staged-stock page: units waiting in staging."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import stock_in_staging


@report_group.command("stock-in-staging")
@CSV_OPTION
@click.pass_obj
def stock_in_staging_command(app: AppContext, csv_target: str | None) -> int:
    """Stock sitting in staging, which is neither on the shelf nor gone."""
    found = app.read(stock_in_staging.stock_waiting)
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
        empty="nothing is sitting in staging",
        closing=lambda: f"{len(found)} items are sitting in staging",
    )
