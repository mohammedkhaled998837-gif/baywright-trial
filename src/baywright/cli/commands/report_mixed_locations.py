"""The mixed-locations page: shelves holding more than one item."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import mixed_locations


@report_group.command("mixed-locations")
@CSV_OPTION
@click.pass_obj
def mixed_locations_command(app: AppContext, csv_target: str | None) -> int:
    """Locations holding two or more items, where a pick has to read twice."""
    found = app.read(mixed_locations.mixed_locations)
    return emit_report(
        app,
        headers=("LOCATION", "ITEMS", "MIXING ALLOWED"),
        rows=[[row.code, str(row.items), "yes" if row.allows_mixing else "no"] for row in found],
        target=csv_target,
        label="locations",
        document=lambda: {
            "count": len(found),
            "locations": [
                {"code": row.code, "items": row.items, "allows_mixing": row.allows_mixing}
                for row in found
            ],
        },
        empty="no location holds more than one item",
        closing=lambda: f"{len(found)} locations hold more than one item",
    )
