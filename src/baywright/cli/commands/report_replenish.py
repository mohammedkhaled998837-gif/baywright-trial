"""
The replenishment page: what to carry forward to the pick face.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, ORDER_SCAN_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import replenish


@report_group.command("replenish")
@ORDER_SCAN_LIMIT
@CSV_OPTION
@click.pass_obj
def replenish_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Items whose pick face cannot cover the open orders, and how much to carry forward."""
    found = app.read(replenish.report, limit=limit)
    return emit_report(
        app,
        headers=("SKU", "DEMAND", "PICKABLE", "MOVE", "BULK", "COVERED"),
        rows=[
            [
                row.sku,
                row.demand.format(),
                row.pickable.format(),
                row.move.format(),
                row.bulk.format(),
                "yes" if row.covered else "no",
            ]
            for row in found.rows
        ],
        target=csv_target,
        label="items",
        document=lambda: {
            "items": len(found.rows),
            "move": found.move.format(),
            "blocked": found.blocked,
            "rows": [
                {
                    "sku": row.sku,
                    "demand": row.demand.format(),
                    "pickable": row.pickable.format(),
                    "move": row.move.format(),
                    "bulk": row.bulk.format(),
                    "covered": row.covered,
                }
                for row in found.rows
            ],
        },
        empty="every pick face covers the open orders",
        closing=lambda: (
            f"{len(found.rows)} items to move, {found.move.format()} in total, "
            f"{found.blocked} with nothing in bulk"
        ),
    )
