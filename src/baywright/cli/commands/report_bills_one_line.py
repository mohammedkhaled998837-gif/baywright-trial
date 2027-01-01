"""The one-line-bills page: bills that carry a single line."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import bills_one_line


@report_group.command("bills-one-line")
@CSV_OPTION
@click.pass_obj
def bills_one_line_command(app: AppContext, csv_target: str | None) -> int:
    """Live bills with a single line, which is usually a correction posted by hand."""
    found = app.read(bills_one_line.bills_with_one_line)
    return emit_report(
        app,
        headers=("BILL", "PERIOD", "TOTAL"),
        rows=[[bill.number, bill.period, bill.total.format()] for bill in found],
        target=csv_target,
        label="bills",
        document=lambda: {
            "count": len(found),
            "bills": [
                {"number": bill.number, "period": bill.period, "total": bill.total.format()}
                for bill in found
            ],
        },
        empty="no live bill carries a single line",
        closing=lambda: f"{len(found)} live bills carry a single line",
    )
