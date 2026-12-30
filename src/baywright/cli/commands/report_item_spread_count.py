"""The item-spread page: how many places each item is sitting in.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import item_spread_count

SPREAD_HEADERS = ("SKU", "PLACES", "UNITS")


@report_group.command("item-places")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def item_spread_command(app: AppContext, csv_target: str | None) -> int:
    """How many places each item is sitting in, and how many units it has there."""
    found = app.read(item_spread_count.by_item)
    rows = [[row.sku, str(row.places), str(row.units)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=SPREAD_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "items": [
                    {"sku": row.sku, "places": row.places, "units": row.units} for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("nothing is on the shelves")
        return 0
    emit_line(render_table(SPREAD_HEADERS, rows))
    top = found[0]
    emit_line(f"{len(found)} items, {top.sku} sits in {top.places} places")
    return 0
