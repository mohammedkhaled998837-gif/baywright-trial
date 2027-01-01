"""
The item gap page: what arrived and never reached a shelf, by item.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, RECEIPT_SCAN_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import item_putaway_gaps


@report_group.command("item-putaway-gaps")
@RECEIPT_SCAN_LIMIT
@CSV_OPTION
@click.pass_obj
def item_putaway_gaps_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Items with stock that arrived and was never put away."""
    found = app.read(item_putaway_gaps.report, limit=limit)
    return emit_report(
        app,
        headers=("SKU", "RECEIVED", "PLACED", "WAITING"),
        rows=[
            [gap.sku, gap.received.format(), gap.placed.format(), gap.waiting.format()]
            for gap in found.items
        ],
        target=csv_target,
        label="items",
        document=lambda: {
            "checked": found.checked,
            "waiting": found.waiting.format(),
            "items": [
                {
                    "sku": gap.sku,
                    "received": gap.received.format(),
                    "placed": gap.placed.format(),
                    "waiting": gap.waiting.format(),
                }
                for gap in found.items
            ],
        },
        empty=f"everything received on {found.checked} receipts has reached a shelf",
        closing=lambda: f"{len(found.items)} items waiting, {found.waiting.format()} in total",
    )
