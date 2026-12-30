"""
How long counts wait between being opened and being posted.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import count_post_lag

HEADERS = ("COUNT", "OPENED", "POSTED", "MINUTES")


@report_group.command("count-post-lag")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=count_post_lag.MAX_ROWS,
    show_default=True,
    help="How many counts to read.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def count_post_lag_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """How long each count waited to post, the longest first."""
    found = app.read(count_post_lag.report, limit=limit)
    rows = [
        [
            row.number,
            row.opened_at.date().isoformat(),
            "" if row.posted_at is None else row.posted_at.date().isoformat(),
            "" if row.minutes is None else str(row.minutes),
        ]
        for row in found.rows
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="counts")
    if app.json_output:
        emit_json(
            {
                "waiting": found.waiting,
                "longest": found.longest,
                "average": found.average,
                "counts": [
                    {
                        "number": row.number,
                        "opened_at": row.opened_at.isoformat(),
                        "posted_at": None if row.posted_at is None else row.posted_at.isoformat(),
                        "minutes": row.minutes,
                    }
                    for row in found.rows
                ],
            }
        )
        return 0
    if not found.rows:
        emit_line("no count has been opened yet")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{len(found.rows)} counts, {found.waiting} still open, average {found.average} minutes"
    )
    return 0
