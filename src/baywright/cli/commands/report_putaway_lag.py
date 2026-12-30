"""
The putaway lag page: how long received stock waited for a shelf.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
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
    type=int,
    default=putaway_lag.MAX_ROWS,
    show_default=True,
    help="How many posted receipts to check.",
)
@click.option(
    "--unplaced-only",
    "unplaced_only",
    is_flag=True,
    help="Only the receipts whose stock was never put away.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the waits as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def putaway_lag_command(
    app: AppContext, limit: int, unplaced_only: bool, csv_target: str | None
) -> int:
    """How long each posted receipt's stock waited before it reached a shelf."""
    found = app.read(putaway_lag.report, limit=limit, unplaced_only=unplaced_only)
    if csv_target is not None:
        return emit_csv(
            headers=HEADERS,
            rows=[
                [
                    row.number,
                    row.posted_at.isoformat(),
                    "" if row.placed_at is None else row.placed_at.isoformat(),
                    _wait(row),
                ]
                for row in found.rows
            ],
            target=csv_target,
            label="waits",
        )
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found.rows:
        emit_line("no receipt has been posted yet")
        return 0
    rows = [
        [
            row.number,
            row.posted_at.isoformat(),
            "-" if row.placed_at is None else row.placed_at.isoformat(),
            _wait(row),
        ]
        for row in found.rows
    ]
    emit_line(render_table(HEADERS, rows))
    tail = "" if found.longest is None else f", longest {found.longest} minutes"
    emit_line(f"{found.checked} posted receipts, {found.unplaced} never placed{tail}")
    return 0
