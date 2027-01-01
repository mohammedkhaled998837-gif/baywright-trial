"""The late-arrivals page: receipts posted after the day they were expected."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import receipt_expected_late


@report_group.command("receipt-late")
@click.option(
    "--supplier",
    "supplier",
    default=None,
    help="Only one supplier's deliveries, by partner code.",
)
@CSV_OPTION
@click.pass_obj
def receipt_late_command(app: AppContext, supplier: str | None, csv_target: str | None) -> int:
    """Receipts posted after the day they were expected, month by month."""
    found = app.read(receipt_expected_late.by_month, supplier=supplier)

    def closing() -> str:
        worst = min(found, key=lambda month: (-month.share_basis_points, month.month))
        return f"{len(found)} months, {worst.month} was {percent(worst.share_basis_points)}% late"

    return emit_report(
        app,
        headers=("MONTH", "PROMISED", "LATE", "WORST DAYS", "LATE %"),
        rows=[
            [
                month.month,
                str(month.promised),
                str(month.late),
                str(month.worst_days),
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
                    "promised": month.promised,
                    "late": month.late,
                    "worst_days": month.worst_days,
                    "share_basis_points": month.share_basis_points,
                }
                for month in found
            ],
        },
        empty="no receipt has been promised a day and posted",
        closing=closing,
    )
