"""The payment-day page: which day of the week the money arrives on."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import payment_day


@report_group.command("payment-day")
@CSV_OPTION
@click.pass_obj
def payment_day_command(app: AppContext, csv_target: str | None) -> int:
    """What arrived on each weekday, Monday first."""
    found = app.read(payment_day.by_day)

    def closing() -> str:
        best = max(found, key=lambda pair: pair[0].amount.cents)
        return f"{len(found)} days, the most money arrives on {best[0].day}"

    return emit_report(
        app,
        headers=("DAY", "PAYMENTS", "RECEIVED", "SHARE %"),
        rows=[
            [row.day, str(row.payments), row.amount.format(), percent(share)]
            for row, share in found
        ],
        target=csv_target,
        label="days",
        document=lambda: {
            "count": len(found),
            "days": [
                {
                    "day": row.day,
                    "payments": row.payments,
                    "received": row.amount.format(),
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no payment has been received yet",
        closing=closing,
    )
