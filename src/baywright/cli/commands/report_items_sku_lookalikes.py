"""The lookalike-SKU page: two items whose SKUs read the same."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import items_sku_lookalikes


@report_group.command("items-sku-lookalikes")
@CSV_OPTION
@click.pass_obj
def items_sku_lookalikes_command(app: AppContext, csv_target: str | None) -> int:
    """SKUs two items spell differently, which read the same on a pick list."""
    found = app.read(items_sku_lookalikes.lookalikes)
    return emit_report(
        app,
        headers=("SHAPE", "SKUS"),
        rows=[[row.shape, ", ".join(row.skus)] for row in found],
        target=csv_target,
        label="skus",
        document=lambda: {
            "count": len(found),
            "skus": [{"shape": row.shape, "skus": list(row.skus)} for row in found],
        },
        empty="every SKU reads as its own",
        closing=lambda: f"{len(found)} SKUs read the same as another item's",
    )
