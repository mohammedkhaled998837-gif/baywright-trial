"""
The pickable page: how much of each item a picker can reach.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import item_pickable

HEADERS = ("SKU", "NAME", "HELD", "PICKABLE", "STUCK", "SHARE")


@report_group.command("item-pickable")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=item_pickable.MAX_ROWS,
    show_default=True,
    help="How many items to look through.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def item_pickable_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """How much of each item's held stock sits on a pick face."""
    found = app.read(item_pickable.report, limit=limit)
    rows = [
        [
            item.sku,
            item.name,
            item.held.format(),
            item.pickable.format(),
            item.stuck.format(),
            f"{item.share:.0%}",
        ]
        for item in found.items
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found.items:
        emit_line("no item holds any stock")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(f"{len(found.items)} items holding stock, {found.blocked} with none pickable")
    return 0
