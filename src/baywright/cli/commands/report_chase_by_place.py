"""
The waiting page by place: where the unplaced stock is standing.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, STOCK_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import chase_by_place


@report_group.command("chase-by-place")
@STOCK_LIMIT
@CSV_OPTION
@click.pass_obj
def chase_by_place_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Where the stock still waiting for a shelf is standing, the most first."""
    found = app.read(chase_by_place.report, limit=limit)
    return emit_report(
        app,
        headers=("PLACE", "ITEMS", "QUANTITY"),
        rows=[[place.place, str(place.items), place.quantity.format()] for place in found.places],
        target=csv_target,
        label="places",
        document=lambda: {
            "walk": found.walk,
            "quantity": found.quantity.format(),
            "places": [
                {
                    "place": place.place,
                    "items": place.items,
                    "quantity": place.quantity.format(),
                }
                for place in found.places
            ],
        },
        empty="nothing is waiting for a shelf",
        closing=lambda: f"{found.walk} places to walk, {found.quantity.format()} waiting",
    )
