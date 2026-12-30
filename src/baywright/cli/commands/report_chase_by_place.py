"""
The waiting page by place: where the unplaced stock is standing.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import chase_by_place

HEADERS = ("PLACE", "ITEMS", "QUANTITY")


@report_group.command("chase-by-place")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=chase_by_place.MAX_ROWS,
    show_default=True,
    help="How many stock rows to read.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def chase_by_place_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Where the stock still waiting for a shelf is standing, the most first."""
    found = app.read(chase_by_place.report, limit=limit)
    rows = [[place.place, str(place.items), place.quantity.format()] for place in found.places]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="places")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found.places:
        emit_line("nothing is waiting for a shelf")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(f"{found.walk} places to walk, {found.quantity.format()} waiting")
    return 0
