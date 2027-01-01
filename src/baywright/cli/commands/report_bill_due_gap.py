"""The due-gap page: how many days each customer actually gets to pay."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import bill_due_gap


@report_group.command("bill-due-gap")
@CSV_OPTION
@click.pass_obj
def bill_due_gap_command(app: AppContext, csv_target: str | None) -> int:
    """How many days each customer actually gets between the period ending and the day they owe."""
    found = app.read(bill_due_gap.by_customer)

    def closing() -> str:
        top = found[0]
        missing = app.read(bill_due_gap.without_due_day)
        return (
            f"{len(found)} customers, {top.customer} gets {top.average_days} days, "
            f"{missing} bills have no due day"
        )

    return emit_report(
        app,
        headers=("CUSTOMER", "BILLS", "AVERAGE DAYS", "SHORTEST"),
        rows=[
            [row.customer, str(row.bills), str(row.average_days), str(row.shortest)]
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
                    "average_days": row.average_days,
                    "shortest": row.shortest,
                }
                for row in found
            ],
            "without_due_day": app.read(bill_due_gap.without_due_day),
        },
        empty="no bill has been given a day it falls due",
        closing=closing,
    )
