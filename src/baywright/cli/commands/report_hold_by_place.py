"""
The held stock by place: where the stock under a hold is standing.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, LOT_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import hold_by_place


@report_group.command("hold-by-place")
@LOT_LIMIT
@CSV_OPTION
@click.pass_obj
def hold_by_place_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Where the stock under a hold is standing, the most stock first."""
    found = app.read(hold_by_place.report, limit=limit)
    return emit_report(
        app,
        headers=("PLACE", "LOTS", "QUANTITY"),
        rows=[[place.place, str(place.lots), place.quantity.format()] for place in found.places],
        target=csv_target,
        label="places",
        document=lambda: {
            "lots": found.lots,
            "quantity": found.quantity.format(),
            "places": [
                {
                    "place": place.place,
                    "lots": place.lots,
                    "quantity": place.quantity.format(),
                }
                for place in found.places
            ],
        },
        empty="nothing is on hold",
        closing=lambda: (
            f"{found.lots} held lots in {len(found.places)} places, {found.quantity.format()} held"
        ),
    )
