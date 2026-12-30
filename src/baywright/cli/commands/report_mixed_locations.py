"""The mixed-locations page: shelves holding more than one item.

Its own module because the location reports in :mod:`baywright.cli.commands.report_locations`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import mixed_locations

EMPTY_HEADERS = ("LOCATION", "ITEMS", "MIXING ALLOWED")


@report_group.command("mixed-locations")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def mixed_locations_command(app: AppContext, csv_target: str | None) -> int:
    """Locations holding two or more items, where a pick has to read twice."""
    found = app.read(mixed_locations.mixed_locations)
    rows = [[row.code, str(row.items), "yes" if row.allows_mixing else "no"] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="locations")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "locations": [
                    {"code": row.code, "items": row.items, "allows_mixing": row.allows_mixing}
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no location holds more than one item")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} locations hold more than one item")
    return 0
