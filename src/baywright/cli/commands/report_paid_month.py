"""The paid-by-month page: how much money arrived each month."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import paid_month


@report_group.command("paid-month")
@CSV_OPTION
@click.pass_obj
def paid_month_command(app: AppContext, csv_target: str | None) -> int:
    """How much money arrived each month, in how many payments, and what an average one was."""
    found = app.read(paid_month.by_month)

    def closing() -> str:
        busiest = app.read(paid_month.busiest)
        if busiest is None:
            return f"{len(found)} months, no payment has arrived"
        return f"{len(found)} months, {busiest.month} took {busiest.payments} payments"

    return emit_report(
        app,
        headers=("MONTH", "PAYMENTS", "RECEIVED", "AVERAGE"),
        rows=[
            [month.month, str(month.payments), month.received.format(), month.average.format()]
            for month in found
        ],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "months": [
                {
                    "month": month.month,
                    "payments": month.payments,
                    "received": month.received.format(),
                    "average": month.average.format(),
                }
                for month in found
            ],
        },
        empty="no payment has arrived yet",
        closing=closing,
    )
