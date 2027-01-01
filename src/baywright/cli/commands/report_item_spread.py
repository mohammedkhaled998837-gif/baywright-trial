"""The item-spread page: how many shelves one item is scattered over."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import item_spread


def _row(entry: item_spread.SpreadItem) -> list[str]:
    """One item as a row of the page."""
    return [
        entry.sku,
        entry.name,
        str(entry.locations),
        entry.on_hand.format(),
        entry.smallest.format(),
    ]


@report_group.command("item-spread")
@CSV_OPTION
@click.pass_obj
def item_spread_command(app: AppContext, csv_target: str | None) -> int:
    """Which items are scattered over the most shelves."""
    found = app.read(item_spread.report)

    def closing() -> str:
        scattered = sum(1 for entry in found if entry.scattered)
        return f"{len(found)} items, {scattered} of them over more than one shelf"

    return emit_report(
        app,
        headers=("SKU", "NAME", "LOCATIONS", "ON HAND", "SMALLEST"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="items",
        document=lambda: {
            "count": len(found),
            "scattered": sum(1 for entry in found if entry.scattered),
            "items": [
                {
                    "sku": entry.sku,
                    "name": entry.name,
                    "locations": entry.locations,
                    "on_hand": entry.on_hand.format(),
                    "smallest": entry.smallest.format(),
                }
                for entry in found
            ],
        },
        empty="nothing is on a shelf",
        closing=closing,
    )
