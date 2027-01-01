"""The capacity page: the locations with no room left."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import capacity


def _row(entry: capacity.FullLocation) -> list[str]:
    """One full location as a row of the page."""
    return [
        entry.code,
        entry.kind,
        entry.capacity.format(),
        entry.used.format(),
        entry.free.format(),
        f"{entry.share * 100:.1f}%",
    ]


@report_group.command("capacity")
@click.option(
    "--full",
    "threshold",
    type=float,
    default=capacity.DEFAULT_THRESHOLD,
    show_default=True,
    help="Share of capacity a location must be at to be listed, from 0 to 1.",
)
@CSV_OPTION
@click.pass_obj
def capacity_command(app: AppContext, threshold: float, csv_target: str | None) -> int:
    """Which locations have no room left for the next delivery."""
    found = app.read(capacity.report, threshold=threshold)
    return emit_report(
        app,
        headers=("LOCATION", "KIND", "CAPACITY", "USED", "FREE", "FULL"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="locations",
        document=lambda: {
            "threshold": threshold,
            "count": len(found),
            "locations": [
                {
                    "location": entry.code,
                    "kind": entry.kind,
                    "capacity": entry.capacity.format(),
                    "used": entry.used.format(),
                    "free": entry.free.format(),
                    "full": round(entry.share, 4),
                }
                for entry in found
            ],
        },
        empty=f"no location is at {threshold * 100:.0f}% of its capacity",
        closing=lambda: f"{len(found)} locations with no room at {threshold * 100:.0f}%",
    )
