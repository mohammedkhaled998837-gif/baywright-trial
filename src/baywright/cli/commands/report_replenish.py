"""
The replenishment page: what to carry forward to the pick face.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import replenish

HEADERS = ("SKU", "DEMAND", "PICKABLE", "MOVE", "BULK", "COVERED")


@report_group.command("replenish")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=replenish.MAX_ROWS,
    show_default=True,
    help="How many orders and items to look through.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def replenish_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Items whose pick face cannot cover the open orders, and how much to carry forward."""
    found = app.read(replenish.report, limit=limit)
    rows = [
        [
            row.sku,
            row.demand.format(),
            row.pickable.format(),
            row.move.format(),
            row.bulk.format(),
            "yes" if row.covered else "no",
        ]
        for row in found.rows
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found.rows:
        emit_line("every pick face covers the open orders")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{len(found.rows)} items to move, {found.move.format()} in total, "
        f"{found.blocked} with nothing in bulk"
    )
    return 0
