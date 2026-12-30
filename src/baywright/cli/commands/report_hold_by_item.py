"""
The held stock by item: what cannot be sold.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import hold_by_item

HEADERS = ("SKU", "LOTS", "QUANTITY")


@report_group.command("hold-by-item")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=hold_by_item.MAX_ROWS,
    show_default=True,
    help="How many lots and stock rows to read.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def hold_by_item_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Which items have stock under a hold, the most stock first."""
    found = app.read(hold_by_item.report, limit=limit)
    rows = [[item.sku, str(item.lots), item.quantity.format()] for item in found.items]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
                "lots": found.lots,
                "quantity": found.quantity.format(),
                "items": [
                    {"sku": item.sku, "lots": item.lots, "quantity": item.quantity.format()}
                    for item in found.items
                ],
            }
        )
        return 0
    if not found.items:
        emit_line("nothing is on hold")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(f"{found.lots} held lots of {len(found.items)} items, {found.quantity.format()} held")
    return 0
