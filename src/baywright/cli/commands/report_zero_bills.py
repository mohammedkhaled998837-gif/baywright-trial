"""The zero-bills page: live bills that came to nothing."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import zero_bills


@report_group.command("zero-bills")
@CSV_OPTION
@click.pass_obj
def zero_bills_command(app: AppContext, csv_target: str | None) -> int:
    """Live bills that came to nothing at all."""
    found = app.read(zero_bills.bills)
    return emit_report(
        app,
        headers=("CUSTOMER", "BILL", "PERIOD", "LINES"),
        rows=[[bill.customer, bill.number, bill.period, str(bill.lines)] for bill in found],
        target=csv_target,
        label="bills",
        document=lambda: {
            "count": len(found),
            "bills": [
                {
                    "customer": bill.customer,
                    "number": bill.number,
                    "period": bill.period,
                    "lines": bill.lines,
                }
                for bill in found
            ],
        },
        empty="no live bill came to nothing",
        closing=lambda: f"{len(found)} live bills came to nothing",
    )
