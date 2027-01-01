"""The credit-by-month page: how much was credited back each month."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import credit_month


@report_group.command("credit-month")
@CSV_OPTION
@click.pass_obj
def credit_month_command(app: AppContext, csv_target: str | None) -> int:
    """How much was credited back each month, in how many notes, and what an average one was."""
    found = app.read(credit_month.by_month)

    def closing() -> str:
        heaviest = app.read(credit_month.heaviest)
        if heaviest is None:
            return f"{len(found)} months, nothing has been credited back"
        return f"{len(found)} months, {heaviest.month} gave back {heaviest.credited.format()}"

    return emit_report(
        app,
        headers=("MONTH", "NOTES", "CREDITED", "AVERAGE"),
        rows=[
            [month.month, str(month.notes), month.credited.format(), month.average.format()]
            for month in found
        ],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "months": [
                {
                    "month": month.month,
                    "notes": month.notes,
                    "credited": month.credited.format(),
                    "average": month.average.format(),
                }
                for month in found
            ],
        },
        empty="no credit note has been written yet",
        closing=closing,
    )
