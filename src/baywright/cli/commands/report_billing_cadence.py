"""The billing-cadence page: how often each customer is actually billed."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import billing_cadence


@report_group.command("billing-cadence")
@CSV_OPTION
@click.pass_obj
def billing_cadence_command(app: AppContext, csv_target: str | None) -> int:
    """The days between each customer's bills, the longest cycle first."""
    found = app.read(billing_cadence.by_customer)

    def closing() -> str:
        slowest = found[0]
        return (
            f"{len(found)} customers, "
            f"the longest cycle is {slowest.customer} at {slowest.longest} days"
        )

    return emit_report(
        app,
        headers=("CUSTOMER", "BILLS", "SHORTEST", "AVERAGE", "LONGEST"),
        rows=[
            [
                entry.customer,
                str(entry.bills),
                str(entry.shortest),
                str(entry.average),
                str(entry.longest),
            ]
            for entry in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [
                {
                    "customer": entry.customer,
                    "bills": entry.bills,
                    "shortest_days": entry.shortest,
                    "average_days": entry.average,
                    "longest_days": entry.longest,
                }
                for entry in found
            ],
        },
        empty="no customer has been billed twice yet",
        closing=closing,
    )
