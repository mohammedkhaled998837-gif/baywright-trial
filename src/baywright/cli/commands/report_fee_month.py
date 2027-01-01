"""The fee-month page: what the fees added after issue came to, month by month."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, format_cents, percent
from baywright.store import fee_month


@report_group.command("fee-month")
@CSV_OPTION
@click.pass_obj
def fee_month_command(app: AppContext, csv_target: str | None) -> int:
    """What the fees added after issue came to in each month they were charged."""
    found = app.read(fee_month.by_month)

    def closing() -> str:
        total = sum(entry.amount.cents for entry in found)
        return f"{len(found)} months, {format_cents(total)} added after issue"

    return emit_report(
        app,
        headers=("MONTH", "FEES", "ADDED", "BILLED", "SHARE %"),
        rows=[
            [
                entry.month,
                str(entry.fees),
                entry.amount.format(),
                entry.billed.format(),
                percent(entry.share),
            ]
            for entry in found
        ],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "total": app.read(fee_month.total).format(),
            "months": [
                {
                    "month": entry.month,
                    "fees": entry.fees,
                    "added": entry.amount.format(),
                    "billed": entry.billed.format(),
                    "share_basis_points": entry.share,
                }
                for entry in found
            ],
        },
        empty="no fee has been added after issue",
        closing=closing,
    )
