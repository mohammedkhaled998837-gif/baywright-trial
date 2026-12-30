"""
How long receipts wait between being written and being posted.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import receipt_post_lag

HEADERS = ("RECEIPT", "OPENED", "POSTED", "MINUTES")


@report_group.command("receipt-post-lag")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=receipt_post_lag.MAX_ROWS,
    show_default=True,
    help="How many receipts to read.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def receipt_post_lag_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """How long each receipt waited to post, the longest first."""
    found = app.read(receipt_post_lag.report, limit=limit)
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
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="receipts")
    if app.json_output:
        emit_json(
            {
                "waiting": found.waiting,
                "longest": found.longest,
                "average": found.average,
                "receipts": [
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
        emit_line("no receipt has been written yet")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{len(found.rows)} receipts, {found.waiting} still draft, average {found.average} minutes"
    )
    return 0
