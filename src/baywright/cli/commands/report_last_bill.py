"""The last-bill page: how long each customer has gone without being billed."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import last_bill


@report_group.command("last-bill")
@CSV_OPTION
@click.pass_obj
def last_bill_command(app: AppContext, csv_target: str | None) -> int:
    """How long each customer has gone without a bill, measured against the newest bill."""
    found = app.read(last_bill.by_customer)
    return emit_report(
        app,
        headers=("CUSTOMER", "LAST BILLED", "DAYS BEHIND"),
        rows=[[row.customer, row.last_billed.isoformat(), str(row.days_behind)] for row in found],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [
                {
                    "customer": row.customer,
                    "last_billed": row.last_billed.isoformat(),
                    "days_behind": row.days_behind,
                }
                for row in found
            ],
        },
        empty="no bill has been issued yet",
        closing=lambda: (
            f"{len(found)} customers, {found[0].customer} is {found[0].days_behind} days behind"
        ),
    )
