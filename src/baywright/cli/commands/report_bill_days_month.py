"""The days-billed page: how many days each month's bills covered."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import bill_days_month


@report_group.command("bill-days-month")
@CSV_OPTION
@click.pass_obj
def bill_days_month_command(app: AppContext, csv_target: str | None) -> int:
    """How many days each month's bills covered, and what one day of them earned."""
    found = app.read(bill_days_month.by_month)

    def closing() -> str:
        top = found[-1]
        return f"{len(found)} months, {top.month} earned {top.per_day.format()} a day"

    return emit_report(
        app,
        headers=("MONTH", "BILLS", "DAYS", "AVERAGE DAYS", "PER DAY"),
        rows=[
            [
                month.month,
                str(month.bills),
                str(month.days),
                str(month.average_days),
                month.per_day.format(),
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
                    "bills": month.bills,
                    "days": month.days,
                    "average_days": month.average_days,
                    "per_day": month.per_day.format(),
                }
                for month in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
