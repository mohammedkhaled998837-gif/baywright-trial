"""The location-share page: what part of the units is sitting in each location.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import location_unit_share

PLACE_HEADERS = ("LOCATION", "UNITS", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("location-share")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def location_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of the units on the shelves is sitting in each location."""
    found = app.read(location_unit_share.by_location)
    rows = [[row.code, str(row.units), _percent(share)] for row, share in found]
    if csv_target is not None:
        return emit_csv(headers=PLACE_HEADERS, rows=rows, target=csv_target, label="locations")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "locations": [
                    {
                        "location": row.code,
                        "units": row.units,
                        "share_basis_points": share,
                    }
                    for row, share in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("nothing is on the shelves")
        return 0
    emit_line(render_table(PLACE_HEADERS, rows))
    top, top_share = found[0]
    emit_line(f"{len(found)} places, {top.code} holds {_percent(top_share)}% of the units")
    return 0
