"""
The item gap page: what arrived and never reached a shelf, by item.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import item_putaway_gaps

HEADERS = ("SKU", "RECEIVED", "PLACED", "WAITING")


@report_group.command("item-putaway-gaps")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=item_putaway_gaps.MAX_ROWS,
    show_default=True,
    help="How many receipts and items to look through.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def item_putaway_gaps_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Items with stock that arrived and was never put away."""
    found = app.read(item_putaway_gaps.report, limit=limit)
    rows = [
        [gap.sku, gap.received.format(), gap.placed.format(), gap.waiting.format()]
        for gap in found.items
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found.items:
        emit_line(f"everything received on {found.checked} receipts has reached a shelf")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(f"{len(found.items)} items waiting, {found.waiting.format()} in total")
    return 0
