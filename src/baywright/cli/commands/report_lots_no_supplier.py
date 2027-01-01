"""The untraceable-lots page: lots that arrived from nobody."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import lots_no_supplier


@report_group.command("lots-no-supplier")
@CSV_OPTION
@click.pass_obj
def lots_no_supplier_command(app: AppContext, csv_target: str | None) -> int:
    """Lots with no supplier, which a recall cannot trace back to a delivery."""
    found = app.read(lots_no_supplier.lots_without_supplier)
    return emit_report(
        app,
        headers=("LOT", "SKU", "RECEIVED AT"),
        rows=[[row.code, row.sku, row.received_at] for row in found],
        target=csv_target,
        label="lots",
        document=lambda: {
            "count": len(found),
            "lots": [
                {"code": row.code, "sku": row.sku, "received_at": row.received_at} for row in found
            ],
        },
        empty="every live lot names its supplier",
        closing=lambda: f"{len(found)} live lots name no supplier",
    )
