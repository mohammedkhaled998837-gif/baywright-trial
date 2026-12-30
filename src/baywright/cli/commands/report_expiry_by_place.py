"""
The expiry page by place: which shelves hold what goes off soon.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import expiry_by_place, expiry_soon

HEADERS = ("PLACE", "LOTS", "QUANTITY", "SOONEST")


@report_group.command("expiry-by-place")
@click.option(
    "--days",
    "days",
    type=int,
    default=expiry_soon.DEFAULT_DAYS,
    show_default=True,
    help="How far ahead to look, in days.",
)
@click.option(
    "--as-of", "as_of", default=None, help="Day to count from, YYYY-MM-DD. Default: today."
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def expiry_by_place_command(
    app: AppContext, days: int, as_of: str | None, csv_target: str | None
) -> int:
    """Which shelves hold stock that expires inside the window, soonest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(expiry_by_place.report, as_of=day, within_days=days)
    rows = [
        [place.place, str(place.lots), place.quantity.format(), place.soonest.isoformat()]
        for place in found.places
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="places")
    if app.json_output:
        emit_json(
            {
                "as_of": found.as_of.isoformat(),
                "within_days": found.within_days,
                "walk": found.walk,
                "quantity": found.quantity.format(),
                "places": [
                    {
                        "place": place.place,
                        "lots": place.lots,
                        "quantity": place.quantity.format(),
                        "soonest": place.soonest.isoformat(),
                    }
                    for place in found.places
                ],
            }
        )
        return 0
    if not found.places:
        emit_line(f"nothing expires in the next {found.within_days} days")
        return 0
    emit_line(render_table(HEADERS, rows))
    quantity = found.quantity.format()
    emit_line(f"{found.walk} places to walk, {quantity} expiring in {found.within_days} days")
    return 0
