"""The void-by-month page: how many bills each month lost to a void."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import void_month


@report_group.command("void-month")
@CSV_OPTION
@click.pass_obj
def void_month_command(app: AppContext, csv_target: str | None) -> int:
    """How many bills each month lost to a void, and what money came off the book."""
    found = app.read(void_month.by_month)

    def closing() -> str:
        worst = app.read(void_month.worst)
        if worst is None:
            return f"{len(found)} months, no bill has been voided"
        share = percent(worst.share_basis_points)
        return f"{len(found)} months, {worst.month} voided {share}% of its bills"

    return emit_report(
        app,
        headers=("MONTH", "ISSUED", "VOIDED", "LOST", "SHARE %"),
        rows=[
            [
                month.month,
                str(month.issued),
                str(month.voided),
                month.lost.format(),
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
                    "voided": month.voided,
                    "lost": month.lost.format(),
                    "share_basis_points": month.share_basis_points,
                }
                for month in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
