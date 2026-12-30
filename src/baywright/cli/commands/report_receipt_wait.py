"""The receipt-wait page: how long stock waited between arriving and being booked in.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import receipt_wait

WAIT_HEADERS = ("MONTH", "POSTED", "WAITING", "AVERAGE DAYS", "LONGEST")


@report_group.command("receipt-wait")
@click.option(
    "--months",
    "months",
    type=click.IntRange(min=1),
    default=None,
    help="Only the newest few months, for example 3 for the quarter.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def receipt_wait_command(app: AppContext, months: int | None, csv_target: str | None) -> int:
    """How long stock waited between arriving and being booked in, month by month."""
    found = app.read(receipt_wait.by_month, months=months)
    rows = [
        [
            month.month,
            str(month.posted),
            str(month.waiting),
            str(month.average_days),
            str(month.longest),
        ]
        for month in found
    ]
    if csv_target is not None:
        return emit_csv(headers=WAIT_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": month.month,
                        "posted": month.posted,
                        "waiting": month.waiting,
                        "average_days": month.average_days,
                        "longest": month.longest,
                    }
                    for month in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no receipt has been created yet")
        return 0
    emit_line(render_table(WAIT_HEADERS, rows))
    worst = app.read(receipt_wait.worst)
    if worst is None:
        emit_line(f"{len(found)} months, nothing has been posted yet")
        return 0
    emit_line(f"{len(found)} months, {worst.month} waited {worst.average_days} days on average")
    return 0
