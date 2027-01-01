"""The quarantined-stock page: units nobody trusts yet."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import stock_in_quarantine


@report_group.command("stock-in-quarantine")
@CSV_OPTION
@click.pass_obj
def stock_in_quarantine_command(app: AppContext, csv_target: str | None) -> int:
    """Stock held in quarantine, which is money frozen until somebody decides."""
    found = app.read(stock_in_quarantine.stock_held)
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
        empty="nothing is held in quarantine",
        closing=lambda: f"{len(found)} items are held in quarantine",
    )
