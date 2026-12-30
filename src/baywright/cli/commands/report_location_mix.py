"""The location-mix page: how many different items each location holds.

Its own module because the stock reports in
:mod:`baywright.cli.commands.report_work` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import location_mix

MIX_HEADERS = ("LOCATION", "KIND", "ITEMS", "QUANTITY")


def _row(entry: location_mix.LocationMix) -> list[str]:
    """One location as a row of the page."""
    return [entry.code, entry.kind, str(entry.items), entry.quantity.format()]


@report_group.command("location-mix")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def location_mix_command(app: AppContext, csv_target: str | None) -> int:
    """How many different items each location is holding."""
    found = app.read(location_mix.report)
    rows = [_row(entry) for entry in found]
    if csv_target is not None:
        return emit_csv(headers=MIX_HEADERS, rows=rows, target=csv_target, label="locations")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "locations": [
                    {
                        "location": entry.code,
                        "kind": entry.kind,
                        "items": entry.items,
                        "quantity": entry.quantity.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no location is holding stock")
        return 0
    emit_line(render_table(MIX_HEADERS, rows))
    emit_line(f"{len(found)} locations in use, the busiest holds {found[0].items} items")
    return 0
