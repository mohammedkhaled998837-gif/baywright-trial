"""The overfilled-locations page: shelves holding more than they may."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import locations_overfilled


@report_group.command("locations-overfilled")
@CSV_OPTION
@click.pass_obj
def locations_overfilled_command(app: AppContext, csv_target: str | None) -> int:
    """Locations holding more than their capacity, where the next putaway fills a full shelf."""
    found = app.read(locations_overfilled.overfilled_locations)
    return emit_report(
        app,
        headers=("LOCATION", "HELD", "CAPACITY", "OVER"),
        rows=[
            [row.code, row.held.format(), row.capacity.format(), row.over.format()] for row in found
        ],
        target=csv_target,
        label="locations",
        document=lambda: {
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
        },
        empty="no location is over its capacity",
        closing=lambda: f"{len(found)} locations are over capacity",
    )
