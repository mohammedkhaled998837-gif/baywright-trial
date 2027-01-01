"""
The expiry page by place: which shelves hold what goes off soon.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import expiry_by_place, expiry_soon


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
@CSV_OPTION
@click.pass_obj
def expiry_by_place_command(
    app: AppContext, days: int, as_of: str | None, csv_target: str | None
) -> int:
    """Which shelves hold stock that expires inside the window, soonest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(expiry_by_place.report, as_of=day, within_days=days)

    def closing() -> str:
        quantity = found.quantity.format()
        return f"{found.walk} places to walk, {quantity} expiring in {found.within_days} days"

    return emit_report(
        app,
        headers=("PLACE", "LOTS", "QUANTITY", "SOONEST"),
        rows=[
            [place.place, str(place.lots), place.quantity.format(), place.soonest.isoformat()]
            for place in found.places
        ],
        target=csv_target,
        label="places",
        document=lambda: {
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
        },
        empty=f"nothing expires in the next {found.within_days} days",
        closing=closing,
    )
