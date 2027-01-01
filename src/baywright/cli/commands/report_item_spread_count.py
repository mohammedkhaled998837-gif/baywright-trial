"""The item-spread page: how many places each item is sitting in."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import item_spread_count


@report_group.command("item-places")
@CSV_OPTION
@click.pass_obj
def item_spread_command(app: AppContext, csv_target: str | None) -> int:
    """How many places each item is sitting in, and how many units it has there."""
    found = app.read(item_spread_count.by_item)
    return emit_report(
        app,
        headers=("SKU", "PLACES", "UNITS"),
        rows=[[row.sku, str(row.places), str(row.units)] for row in found],
        target=csv_target,
        label="items",
        document=lambda: {
            "count": len(found),
            "items": [{"sku": row.sku, "places": row.places, "units": row.units} for row in found],
        },
        empty="nothing is on the shelves",
        closing=lambda: f"{len(found)} items, {found[0].sku} sits in {found[0].places} places",
    )
