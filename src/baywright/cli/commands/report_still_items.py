"""The still-items page: items holding stock that have never moved."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import still_items


@report_group.command("still-items")
@CSV_OPTION
@click.pass_obj
def still_items_command(app: AppContext, csv_target: str | None) -> int:
    """Items that are holding stock and have never moved."""
    found = app.read(still_items.never_moved)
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
        empty="every item holding stock has moved",
        closing=lambda: (
            f"{len(found)} items never moved, {found[0].sku} holds {found[0].units} units"
        ),
    )
