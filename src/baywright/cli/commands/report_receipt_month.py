"""The receipt-by-month page: how many receipts arrived each month."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import receipt_month


@report_group.command("receipt-month")
@CSV_OPTION
@click.pass_obj
def receipt_month_command(app: AppContext, csv_target: str | None) -> int:
    """How many receipts arrived each month, and how many of them were posted."""
    found = app.read(receipt_month.by_month)

    def closing() -> str:
        worst = app.read(receipt_month.worst)
        if worst is None:
            return f"{len(found)} months, nothing has arrived"
        share = percent(worst.posted_share_basis_points)
        return f"{len(found)} months, {worst.month} posted {share}% of what arrived"

    return emit_report(
        app,
        headers=("MONTH", "RECEIPTS", "POSTED", "POSTED %"),
        rows=[
            [
                month.month,
                str(month.receipts),
                str(month.posted),
                percent(month.posted_share_basis_points),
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
                    "receipts": month.receipts,
                    "posted": month.posted,
                    "posted_share_basis_points": month.posted_share_basis_points,
                }
                for month in found
            ],
        },
        empty="no receipt has been created yet",
        closing=closing,
    )
