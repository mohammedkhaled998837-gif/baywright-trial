"""The place-kinds page: how many kinds of item each place holds.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import location_item_count

KINDS_HEADERS = ("LOCATION", "KINDS", "UNITS")


@report_group.command("place-kinds")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def place_kinds_command(app: AppContext, csv_target: str | None) -> int:
    """How many kinds of item each place holds, and how many units they come to."""
    found = app.read(location_item_count.by_location)
    rows = [[row.code, str(row.kinds), str(row.units)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=KINDS_HEADERS, rows=rows, target=csv_target, label="locations")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "locations": [
                    {"location": row.code, "kinds": row.kinds, "units": row.units} for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("nothing is on the shelves")
        return 0
    emit_line(render_table(KINDS_HEADERS, rows))
    top = found[0]
    emit_line(f"{len(found)} places, {top.code} holds {top.kinds} kinds")
    return 0
