"""The undated-items page: active items with no shelf life.

Its own module because the item reports in :mod:`baywright.cli.commands.report_item` already
fill a page; the group object is imported from there so the command sits under ``bay report``
with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import items_no_shelf_life

EMPTY_HEADERS = ("SKU", "NAME")


@report_group.command("items-no-shelf-life")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def items_no_shelf_life_command(app: AppContext, csv_target: str | None) -> int:
    """Active items with no shelf life, which is stock that never expires on paper."""
    found = app.read(items_no_shelf_life.items_without_shelf_life)
    rows = [[row.sku, row.name] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {"count": len(found), "items": [{"sku": row.sku, "name": row.name} for row in found]}
        )
        return 0
    if not found:
        emit_line("every active item has a shelf life")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} active items have no shelf life")
    return 0
