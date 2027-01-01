"""The item-yield page: which items the storage money comes from."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import item_yield


@report_group.command("item-yield")
@CSV_OPTION
@click.pass_obj
def item_yield_command(app: AppContext, csv_target: str | None) -> int:
    """What each item earned in storage money, the biggest earner first."""
    found = app.read(item_yield.by_item)
    return emit_report(
        app,
        headers=("ITEM", "CHARGES", "UNIT-DAYS", "CHARGED", "PER 1000"),
        rows=[
            [
                entry.sku,
                str(entry.charges),
                entry.quantity_days,
                entry.amount.format(),
                entry.yield_per_thousand.format(),
            ]
            for entry in found
        ],
        target=csv_target,
        label="items",
        document=lambda: {
            "count": len(found),
            "items": [
                {
                    "item": entry.sku,
                    "charges": entry.charges,
                    "unit_days": entry.quantity_days,
                    "charged": entry.amount.format(),
                    "per_thousand": entry.yield_per_thousand.format(),
                }
                for entry in found
            ],
        },
        empty="no storage charge has been priced yet",
        closing=lambda: (
            f"{len(found)} items, the best earner is {found[0].sku} at {found[0].amount.format()}"
        ),
    )
