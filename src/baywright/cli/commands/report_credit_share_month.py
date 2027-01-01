"""The credit-share-by-month page: what part of a month's billing was given back."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import credit_share_month


@report_group.command("credit-share-month")
@CSV_OPTION
@click.pass_obj
def credit_share_month_command(app: AppContext, csv_target: str | None) -> int:
    """What part of each month's billing was given back in credit notes."""
    found = app.read(credit_share_month.by_month)

    def closing() -> str:
        worst = min(found, key=lambda month: (-month.share_basis_points, month.month))
        return f"{len(found)} months, {worst.month} gave back {percent(worst.share_basis_points)}%"

    return emit_report(
        app,
        headers=("MONTH", "BILLED", "CREDITED", "SHARE %"),
        rows=[
            [
                month.month,
                month.billed.format(),
                month.credited.format(),
                percent(month.share_basis_points),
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
                    "billed": month.billed.format(),
                    "credited": month.credited.format(),
                    "share_basis_points": month.share_basis_points,
                }
                for month in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
