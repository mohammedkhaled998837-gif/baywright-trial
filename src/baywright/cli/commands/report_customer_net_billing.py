"""The net-billing page: what each customer was billed net of what was given back."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import customer_net_billing


@report_group.command("customer-net-billing")
@CSV_OPTION
@click.pass_obj
def customer_net_billing_command(app: AppContext, csv_target: str | None) -> int:
    """What each customer was billed net of what was given back, and its part of the book."""
    found = app.read(customer_net_billing.by_customer)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} customers, {top.customer} is {percent(top_share)}% of the book"

    return emit_report(
        app,
        headers=("CUSTOMER", "BILLED", "CREDITED", "NET", "SHARE %"),
        rows=[
            [
                row.customer,
                row.billed.format(),
                row.credited.format(),
                row.net.format(),
                percent(share),
            ]
            for row, share in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [
                {
                    "customer": row.customer,
                    "billed": row.billed.format(),
                    "credited": row.credited.format(),
                    "net": row.net.format(),
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
