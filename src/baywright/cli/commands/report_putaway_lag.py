"""
The putaway lag page: how long received stock waited for a shelf.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import csv_option
from baywright.cli.render.report import emit_report
from baywright.store import putaway_lag

HEADERS = ("NUMBER", "POSTED", "PLACED", "WAIT")


def _wait(row: putaway_lag.LagRow) -> str:
    """The wait as the page prints it: minutes, hours, or the fact that it never happened."""
    minutes = row.minutes
    if minutes is None:
        return "never placed"
    if minutes < 60:
        return f"{minutes}m"
    return f"{minutes // 60}h {minutes % 60:02d}m"


@report_group.command("putaway-lag")
@click.option(
    "--limit",
    "limit",
    type=click.IntRange(1, 500),
    default=None,
    help="How many posted receipts to check.",
)
@click.option(
    "--unplaced-only",
    "unplaced_only",
    is_flag=True,
    help="Only the receipts whose stock was never put away.",
)
@csv_option("waits")
@click.pass_obj
def putaway_lag_command(
    app: AppContext, limit: int | None, unplaced_only: bool, csv_target: str | None
) -> int:
    """How long each posted receipt's stock waited before it reached a shelf."""
    found = app.read(putaway_lag.report, limit=limit, unplaced_only=unplaced_only)
    missing = "" if csv_target is not None else "-"
    tail = "" if found.longest is None else f", longest {found.longest} minutes"
    return emit_report(
        app,
        headers=HEADERS,
        rows=[
            [
                row.number,
                row.posted_at.isoformat(),
                missing if row.placed_at is None else row.placed_at.isoformat(),
                _wait(row),
            ]
            for row in found.rows
        ],
        target=csv_target,
        label="waits",
        document=lambda: {
            "checked": found.checked,
            "unplaced": found.unplaced,
            "longest": found.longest,
            "rows": [
                {
                    "number": row.number,
                    "posted_at": row.posted_at.isoformat(),
                    "placed_at": None if row.placed_at is None else row.placed_at.isoformat(),
                    "minutes": row.minutes,
                }
                for row in found.rows
            ],
        },
        empty="no receipt has been posted yet",
        closing=f"{found.checked} posted receipts, {found.unplaced} never placed{tail}",
    )
