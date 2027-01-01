"""
The pickable page: how much of each item a picker can reach.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import item_pickable


@report_group.command("item-pickable")
@click.option(
    "--limit",
    "limit",
    type=click.IntRange(1, 500),
    default=None,
    help="How many items to look through.",
)
@CSV_OPTION
@click.pass_obj
def item_pickable_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """How much of each item's held stock sits on a pick face."""
    found = app.read(item_pickable.report, limit=limit)
    return emit_report(
        app,
        headers=("SKU", "NAME", "HELD", "PICKABLE", "STUCK", "SHARE"),
        rows=[
            [
                item.sku,
                item.name,
                item.held.format(),
                item.pickable.format(),
                item.stuck.format(),
                f"{item.share:.0%}",
            ]
            for item in found.items
        ],
        target=csv_target,
        label="items",
        document=lambda: {
            "items": len(found.items),
            "blocked": found.blocked,
            "rows": [
                {
                    "sku": item.sku,
                    "name": item.name,
                    "held": item.held.format(),
                    "pickable": item.pickable.format(),
                    "stuck": item.stuck.format(),
                    "share": round(item.share, 4),
                }
                for item in found.items
            ],
        },
        empty="no item holds any stock",
        closing=lambda: (
            f"{len(found.items)} items holding stock, {found.blocked} with none pickable"
        ),
    )
