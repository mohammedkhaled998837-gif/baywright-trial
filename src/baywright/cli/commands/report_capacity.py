"""The capacity page: the locations with no room left.

Its own module because the stock reports in
:mod:`baywright.cli.commands.report_work` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import capacity

CAPACITY_HEADERS = ("LOCATION", "KIND", "CAPACITY", "USED", "FREE", "FULL")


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
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def capacity_command(app: AppContext, threshold: float, csv_target: str | None) -> int:
    """Which locations have no room left for the next delivery."""
    found = app.read(capacity.report, threshold=threshold)
    rows = [_row(entry) for entry in found]
    if csv_target is not None:
        return emit_csv(headers=CAPACITY_HEADERS, rows=rows, target=csv_target, label="locations")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found:
        emit_line(f"no location is at {threshold * 100:.0f}% of its capacity")
        return 0
    emit_line(render_table(CAPACITY_HEADERS, rows))
    emit_line(f"{len(found)} locations with no room at {threshold * 100:.0f}%")
    return 0
