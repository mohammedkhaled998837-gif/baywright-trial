"""The write-off places: where stock gets written off."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import write_off_places


@report_group.command("write-off-places")
@CSV_OPTION
@click.pass_obj
def write_off_places_command(app: AppContext, csv_target: str | None) -> int:
    """Write-offs added up by location, which is where a problem sits."""
    found = app.read(write_off_places.by_place)
    return emit_report(
        app,
        headers=("PLACE", "WRITE-OFFS", "UNITS"),
        rows=[[row.place, str(row.write_offs), row.quantity.format()] for row in found],
        target=csv_target,
        label="places",
        document=lambda: {
            "count": len(found),
            "places": [
                {
                    "place": row.place,
                    "write_offs": row.write_offs,
                    "quantity": row.quantity.format(),
                }
                for row in found
            ],
        },
        empty="nothing has been written off",
        closing=lambda: f"{len(found)} places have had stock written off",
    )
