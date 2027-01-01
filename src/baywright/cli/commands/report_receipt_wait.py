"""The receipt-wait page: how long stock waited between arriving and being booked in."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import receipt_wait


@report_group.command("receipt-wait")
@click.option(
    "--months",
    "months",
    type=click.IntRange(min=1),
    default=None,
    help="Only the newest few months, for example 3 for the quarter.",
)
@CSV_OPTION
@click.pass_obj
def receipt_wait_command(app: AppContext, months: int | None, csv_target: str | None) -> int:
    """How long stock waited between arriving and being booked in, month by month."""
    found = app.read(receipt_wait.by_month, months=months)

    def closing() -> str:
        worst = app.read(receipt_wait.worst)
        if worst is None:
            return f"{len(found)} months, nothing has been posted yet"
        return f"{len(found)} months, {worst.month} waited {worst.average_days} days on average"

    return emit_report(
        app,
        headers=("MONTH", "POSTED", "WAITING", "AVERAGE DAYS", "LONGEST"),
        rows=[
            [
                month.month,
                str(month.posted),
                str(month.waiting),
                str(month.average_days),
                str(month.longest),
            ]
            for month in found
        ],
        target=csv_target,
        label="months",
        document=lambda: {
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
        },
        empty="no receipt has been created yet",
        closing=closing,
    )
