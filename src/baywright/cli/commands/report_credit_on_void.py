"""The credit-on-void page: credits written against bills that were already voided."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import credit_on_void


@report_group.command("credit-on-void")
@CSV_OPTION
@click.pass_obj
def credit_on_void_command(app: AppContext, csv_target: str | None) -> int:
    """Credits written against bills that were already voided."""
    found = app.read(credit_on_void.credits_on_void)
    return emit_report(
        app,
        headers=("BILL", "REASON", "AMOUNT"),
        rows=[[row.bill, row.reason, row.amount.format()] for row in found],
        target=csv_target,
        label="credits",
        document=lambda: {
            "count": len(found),
            "credits": [
                {"bill": row.bill, "reason": row.reason, "amount": row.amount.format()}
                for row in found
            ],
        },
        empty="no credit has been written against a voided bill",
        closing=lambda: (
            f"{len(found)} credits against voided bills, "
            f"{app.read(credit_on_void.money).format()} given back twice"
        ),
    )
