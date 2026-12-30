"""The overfilled-locations page: shelves holding more than they may.

Its own module because the location reports in :mod:`baywright.cli.commands.report_locations`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import locations_overfilled

EMPTY_HEADERS = ("LOCATION", "HELD", "CAPACITY", "OVER")


@report_group.command("locations-overfilled")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def locations_overfilled_command(app: AppContext, csv_target: str | None) -> int:
    """Locations holding more than their capacity, where the next putaway fills a full shelf."""
    found = app.read(locations_overfilled.overfilled_locations)
    rows = [
        [row.code, row.held.format(), row.capacity.format(), row.over.format()] for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="locations")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "locations": [
                    {
                        "code": row.code,
                        "held": row.held.format(),
                        "capacity": row.capacity.format(),
                        "over": row.over.format(),
                    }
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no location is over its capacity")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} locations are over capacity")
    return 0
