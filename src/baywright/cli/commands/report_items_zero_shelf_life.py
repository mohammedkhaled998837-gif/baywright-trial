"""The expires-on-arrival page: items with a shelf life of no days.

Its own module because the item reports in :mod:`baywright.cli.commands.report_item` already
fill a page; the group object is imported from there so the command sits under ``bay report``
with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import items_zero_shelf_life

EMPTY_HEADERS = ("SKU", "NAME")


@report_group.command("items-zero-shelf-life")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def items_zero_shelf_life_command(app: AppContext, csv_target: str | None) -> int:
    """Items that expire the day they arrive, which allocation never takes."""
    found = app.read(items_zero_shelf_life.items_with_zero_shelf_life)
    rows = [[row.sku, row.name] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {"count": len(found), "items": [{"sku": row.sku, "name": row.name} for row in found]}
        )
        return 0
    if not found:
        emit_line("no active item has a shelf life of zero days")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} active items expire the day they arrive")
    return 0
