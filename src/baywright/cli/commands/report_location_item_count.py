"""The place-kinds page: how many kinds of item each place holds."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import location_item_count


@report_group.command("place-kinds")
@CSV_OPTION
@click.pass_obj
def place_kinds_command(app: AppContext, csv_target: str | None) -> int:
    """How many kinds of item each place holds, and how many units they come to."""
    found = app.read(location_item_count.by_location)
    return emit_report(
        app,
        headers=("LOCATION", "KINDS", "UNITS"),
        rows=[[row.code, str(row.kinds), str(row.units)] for row in found],
        target=csv_target,
        label="locations",
        document=lambda: {
            "count": len(found),
            "locations": [
                {"location": row.code, "kinds": row.kinds, "units": row.units} for row in found
            ],
        },
        empty="nothing is on the shelves",
        closing=lambda: f"{len(found)} places, {found[0].code} holds {found[0].kinds} kinds",
    )
