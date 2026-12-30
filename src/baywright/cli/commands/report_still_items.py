"""The still-items page: items holding stock that have never moved.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import still_items

STILL_HEADERS = ("SKU", "UNITS", "PLACES")


@report_group.command("still-items")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def still_items_command(app: AppContext, csv_target: str | None) -> int:
    """Items that are holding stock and have never moved."""
    found = app.read(still_items.never_moved)
    rows = [[row.sku, str(row.units), str(row.places)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=STILL_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "items": [
                    {"sku": row.sku, "units": row.units, "places": row.places} for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every item holding stock has moved")
        return 0
    emit_line(render_table(STILL_HEADERS, rows))
    top = found[0]
    emit_line(f"{len(found)} items never moved, {top.sku} holds {top.units} units")
    return 0
