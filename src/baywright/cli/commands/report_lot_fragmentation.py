"""The lot-fragmentation page: items spread over too many lots."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import lot_fragmentation


@report_group.command("lot-fragmentation")
@CSV_OPTION
@click.pass_obj
def lot_fragmentation_command(app: AppContext, csv_target: str | None) -> int:
    """Items whose stock sits in four or more lots, which costs a walk on every pick."""
    found = app.read(lot_fragmentation.fragmented_items)
    return emit_report(
        app,
        headers=("SKU", "LOTS", "UNITS"),
        rows=[[row.sku, str(row.lots), row.quantity.format()] for row in found],
        target=csv_target,
        label="items",
        document=lambda: {
            "count": len(found),
            "items": [
                {"sku": row.sku, "lots": row.lots, "quantity": row.quantity.format()}
                for row in found
            ],
        },
        empty="no item is spread over four lots",
        closing=lambda: f"{len(found)} items are spread over four or more lots",
    )
