"""The empty-location page: space that is being paid for and not used.

Its own module because the stock reports in
:mod:`baywright.cli.commands.report_work` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.quantity import Quantity
from baywright.store import locations_empty

EMPTY_HEADERS = ("LOCATION", "KIND", "CAPACITY")


def _row(entry: locations_empty.EmptyLocation) -> list[str]:
    """One empty location as a row of the page."""
    return [entry.code, entry.kind, entry.capacity.format()]


@report_group.command("empty-locations")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def empty_locations_command(app: AppContext, csv_target: str | None) -> int:
    """Which locations are holding nothing."""
    found = app.read(locations_empty.report)
    rows = [_row(entry) for entry in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="locations")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "capacity": Quantity(sum(entry.capacity.milli for entry in found)).format(),
                "locations": [
                    {
                        "location": entry.code,
                        "kind": entry.kind,
                        "capacity": entry.capacity.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every location is holding something")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    spare = Quantity(sum(entry.capacity.milli for entry in found))
    emit_line(f"{len(found)} empty locations, {spare.format()} of capacity spare")
    return 0
