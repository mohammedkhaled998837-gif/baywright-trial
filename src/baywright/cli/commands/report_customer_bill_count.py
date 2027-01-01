"""The bill-count page: how many bills each customer has had."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import customer_bill_count


@report_group.command("customer-bill-count")
@CSV_OPTION
@click.pass_obj
def customer_bill_count_command(app: AppContext, csv_target: str | None) -> int:
    """How many bills each customer has had, and what an average one came to."""
    found = app.read(customer_bill_count.by_customer)
    return emit_report(
        app,
        headers=("CUSTOMER", "BILLS", "CHARGED", "AVERAGE"),
        rows=[
            [row.customer, str(row.bills), row.charged.format(), row.average.format()]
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
                    "charged": row.charged.format(),
                    "average": row.average.format(),
                }
                for row in found
            ],
        },
        empty="no bill has been issued yet",
        closing=lambda: (
            f"{len(found)} customers, {found[0].customer} has had {found[0].bills} bills"
        ),
    )
