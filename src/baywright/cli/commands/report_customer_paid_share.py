"""The paid-share page: what part of the money received came from each customer."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import customer_paid_share


@report_group.command("customer-paid-share")
@CSV_OPTION
@click.pass_obj
def customer_paid_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of the money received came from each customer."""
    found = app.read(customer_paid_share.by_customer)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} customers, {top.customer} is {percent(top_share)}% of the cash"

    return emit_report(
        app,
        headers=("CUSTOMER", "PAYMENTS", "RECEIVED", "SHARE %"),
        rows=[
            [row.customer, str(row.payments), row.received.format(), percent(share)]
            for row, share in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [
                {
                    "customer": row.customer,
                    "payments": row.payments,
                    "received": row.received.format(),
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no payment has arrived yet",
        closing=closing,
    )
