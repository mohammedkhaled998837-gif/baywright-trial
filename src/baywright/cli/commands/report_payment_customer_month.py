"""The paid-by-month page: what each customer paid in each month."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import payment_customer_month


@report_group.command("paid-customer-month")
@CSV_OPTION
@click.pass_obj
def paid_customer_month_command(app: AppContext, csv_target: str | None) -> int:
    """What each customer paid in each month, and what an average payment came to."""
    found = app.read(payment_customer_month.by_customer)

    def closing() -> str:
        top = found[0]
        return (
            f"{len({row.customer for row in found})} customers, "
            f"{top.customer} paid most in {top.month}"
        )

    return emit_report(
        app,
        headers=("CUSTOMER", "MONTH", "PAYMENTS", "RECEIVED", "AVERAGE"),
        rows=[
            [
                row.customer,
                row.month,
                str(row.payments),
                row.received.format(),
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
                    "payments": row.payments,
                    "received": row.received.format(),
                    "average": row.average.format(),
                }
                for row in found
            ],
        },
        empty="no payment has arrived yet",
        closing=closing,
    )
