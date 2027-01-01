"""The dispute-by-month page: how many bills each month ended up disputed."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import dispute_month


@report_group.command("dispute-month")
@CSV_OPTION
@click.pass_obj
def dispute_month_command(app: AppContext, csv_target: str | None) -> int:
    """How many bills each month ended up disputed, and what the arguments held back."""
    found = app.read(dispute_month.by_month)

    def closing() -> str:
        worst = min(found, key=lambda month: (-month.share_basis_points, month.month))
        return (
            f"{len(found)} months, {worst.month} had {percent(worst.share_basis_points)}% disputed"
        )

    return emit_report(
        app,
        headers=("MONTH", "ISSUED", "DISPUTED", "HELD", "SHARE %"),
        rows=[
            [
                month.month,
                str(month.issued),
                str(month.disputed),
                month.held.format(),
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
                    "issued": month.issued,
                    "disputed": month.disputed,
                    "held": month.held.format(),
                    "share_basis_points": month.share_basis_points,
                }
                for month in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
