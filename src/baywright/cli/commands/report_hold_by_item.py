"""
The held stock by item: what cannot be sold.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, LOT_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import hold_by_item


@report_group.command("hold-by-item")
@LOT_LIMIT
@CSV_OPTION
@click.pass_obj
def hold_by_item_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Which items have stock under a hold, the most stock first."""
    found = app.read(hold_by_item.report, limit=limit)
    return emit_report(
        app,
        headers=("SKU", "LOTS", "QUANTITY"),
        rows=[[item.sku, str(item.lots), item.quantity.format()] for item in found.items],
        target=csv_target,
        label="items",
        document=lambda: {
            "lots": found.lots,
            "quantity": found.quantity.format(),
            "items": [
                {"sku": item.sku, "lots": item.lots, "quantity": item.quantity.format()}
                for item in found.items
            ],
        },
        empty="nothing is on hold",
        closing=lambda: (
            f"{found.lots} held lots of {len(found.items)} items, {found.quantity.format()} held"
        ),
    )
