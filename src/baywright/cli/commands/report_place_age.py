"""
The stock that has sat longest, by the place it sits in.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import place_age


@report_group.command("place-age")
@click.option(
    "--days",
    "days",
    type=int,
    default=place_age.DEFAULT_DAYS,
    show_default=True,
    help="How many days make stock old.",
)
@click.option(
    "--as-of", "as_of", default=None, help="Day to count from, YYYY-MM-DD. Default: today."
)
@CSV_OPTION
@click.pass_obj
def place_age_command(app: AppContext, days: int, as_of: str | None, csv_target: str | None) -> int:
    """Which places hold stock older than the mark, the oldest first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(place_age.report, as_of=day, days=days)
    return emit_report(
        app,
        headers=("PLACE", "OLDEST_DAYS", "OLD_QUANTITY", "ON_HAND"),
        rows=[
            [row.place, str(row.oldest_days), row.old_quantity.format(), row.quantity.format()]
            for row in found.rows
        ],
        target=csv_target,
        label="places",
        document=lambda: {
            "as_of": found.as_of.isoformat(),
            "days": found.days,
            "quantity": found.quantity.format(),
            "places": [
                {
                    "place": row.place,
                    "oldest_days": row.oldest_days,
                    "old_quantity": row.old_quantity.format(),
                    "quantity": row.quantity.format(),
                }
                for row in found.rows
            ],
        },
        empty=f"no place holds stock older than {found.days} days",
        closing=lambda: (
            f"{len(found.rows)} places with stock older than {found.days} days, "
            f"{found.quantity.format()} of it"
        ),
    )
