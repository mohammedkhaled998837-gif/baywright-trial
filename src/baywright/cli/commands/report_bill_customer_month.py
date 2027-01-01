"""The customer-by-month page: how many bills each customer got each month."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import bill_customer_month


@report_group.command("bill-customer-month")
@CSV_OPTION
@click.pass_obj
def bill_customer_month_command(app: AppContext, csv_target: str | None) -> int:
    """How many bills each customer got each month, and what they came to."""
    found = app.read(bill_customer_month.by_customer)

    def closing() -> str:
        top = found[0]
        return (
            f"{len({row.customer for row in found})} customers, "
            f"{top.customer} billed most in {top.month}"
        )

    return emit_report(
        app,
        headers=("CUSTOMER", "MONTH", "BILLS", "CHARGED", "AVERAGE"),
        rows=[
            [
                row.customer,
                row.month,
                str(row.bills),
                row.charged.format(),
                row.average.format(),
            ]
            for row in found
        ],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "customers": [
                {
                    "customer": row.customer,
                    "month": row.month,
                    "bills": row.bills,
                    "charged": row.charged.format(),
                    "average": row.average.format(),
                }
                for row in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
