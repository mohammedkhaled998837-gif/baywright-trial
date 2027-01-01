"""The period-length page: how many days each customer's bills cover."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import period_length


@report_group.command("period-length")
@CSV_OPTION
@click.pass_obj
def period_length_command(app: AppContext, csv_target: str | None) -> int:
    """How many days each customer's bills cover, and how long the longest one was."""
    found = app.read(period_length.by_customer)
    return emit_report(
        app,
        headers=("CUSTOMER", "BILLS", "DAYS", "AVERAGE DAYS", "LONGEST"),
        rows=[
            [
                row.customer,
                str(row.bills),
                str(row.total_days),
                str(row.average_days),
                str(row.longest),
            ]
            for row in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [
                {
                    "customer": row.customer,
                    "bills": row.bills,
                    "days": row.total_days,
                    "average_days": row.average_days,
                    "longest": row.longest,
                }
                for row in found
            ],
        },
        empty="no bill has been issued yet",
        closing=lambda: (
            f"{len(found)} customers, "
            f"{found[0].customer} averages {found[0].average_days} days a bill"
        ),
    )
