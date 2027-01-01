"""The credit-share page: what part of each customer's billing was given back."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import customer_credit_share


@report_group.command("customer-credit-share")
@CSV_OPTION
@click.pass_obj
def customer_credit_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of each customer's billing was given back to them in credit notes."""
    found = app.read(customer_credit_share.by_customer)

    def closing() -> str:
        top = found[0]
        return (
            f"{len(found)} customers, "
            f"{top.customer} had {percent(top.share_basis_points)}% given back"
        )

    return emit_report(
        app,
        headers=("CUSTOMER", "BILLED", "CREDITED", "SHARE %"),
        rows=[
            [
                row.customer,
                row.billed.format(),
                row.credited.format(),
                percent(row.share_basis_points),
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
                    "billed": row.billed.format(),
                    "credited": row.credited.format(),
                    "share_basis_points": row.share_basis_points,
                }
                for row in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
