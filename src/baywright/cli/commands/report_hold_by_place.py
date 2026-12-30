"""
The held stock by place: where the stock under a hold is standing.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import hold_by_place

HEADERS = ("PLACE", "LOTS", "QUANTITY")


@report_group.command("hold-by-place")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=hold_by_place.MAX_ROWS,
    show_default=True,
    help="How many lots and stock rows to read.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def hold_by_place_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Where the stock under a hold is standing, the most stock first."""
    found = app.read(hold_by_place.report, limit=limit)
    rows = [[place.place, str(place.lots), place.quantity.format()] for place in found.places]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="places")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found.places:
        emit_line("nothing is on hold")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{found.lots} held lots in {len(found.places)} places, {found.quantity.format()} held"
    )
    return 0
