"""The held-lots page: lots on hold that still hold stock."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import lots_held_with_stock


@report_group.command("lots-held-with-stock")
@CSV_OPTION
@click.pass_obj
def lots_held_with_stock_command(app: AppContext, csv_target: str | None) -> int:
    """Held lots that still hold stock, which is stock nobody lifted the hold on."""
    found = app.read(lots_held_with_stock.lots_with_stock)
    return emit_report(
        app,
        headers=("LOT", "SKU", "UNITS"),
        rows=[[row.code, row.sku, row.quantity.format()] for row in found],
        target=csv_target,
        label="lots",
        document=lambda: {
            "count": len(found),
            "lots": [
                {"code": row.code, "sku": row.sku, "quantity": row.quantity.format()}
                for row in found
            ],
        },
        empty="no held lot still holds stock",
        closing=lambda: f"{len(found)} held lots still hold stock",
    )
