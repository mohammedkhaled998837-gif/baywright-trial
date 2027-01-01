"""The location-share page: what part of the units is sitting in each location."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import location_unit_share


@report_group.command("location-share")
@CSV_OPTION
@click.pass_obj
def location_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of the units on the shelves is sitting in each location."""
    found = app.read(location_unit_share.by_location)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} places, {top.code} holds {percent(top_share)}% of the units"

    return emit_report(
        app,
        headers=("LOCATION", "UNITS", "SHARE %"),
        rows=[[row.code, str(row.units), percent(share)] for row, share in found],
        target=csv_target,
        label="locations",
        document=lambda: {
            "count": len(found),
            "locations": [
                {
                    "location": row.code,
                    "units": row.units,
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="nothing is on the shelves",
        closing=closing,
    )
