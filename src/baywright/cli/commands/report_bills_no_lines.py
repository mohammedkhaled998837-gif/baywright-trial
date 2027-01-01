"""The bare-bills page: live bills that carry no lines."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import bills_no_lines


@report_group.command("bills-no-lines")
@CSV_OPTION
@click.pass_obj
def bills_no_lines_command(app: AppContext, csv_target: str | None) -> int:
    """Live bills that carry no lines, which is a number with nothing behind it."""
    found = app.read(bills_no_lines.bills)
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
        empty="every live bill carries lines",
        closing=lambda: f"{len(found)} live bills carry no lines",
    )
