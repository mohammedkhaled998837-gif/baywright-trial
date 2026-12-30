"""The write-off places: where stock gets written off.

Its own module because the stock reports already fill a page; the group object is imported from
there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import write_off_places

EMPTY_HEADERS = ("PLACE", "WRITE-OFFS", "UNITS")


@report_group.command("write-off-places")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def write_off_places_command(app: AppContext, csv_target: str | None) -> int:
    """Write-offs added up by location, which is where a problem sits."""
    found = app.read(write_off_places.by_place)
    rows = [[row.place, str(row.write_offs), row.quantity.format()] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="places")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "places": [
                    {
                        "place": row.place,
                        "write_offs": row.write_offs,
                        "quantity": row.quantity.format(),
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("nothing has been written off")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} places have had stock written off")
    return 0
