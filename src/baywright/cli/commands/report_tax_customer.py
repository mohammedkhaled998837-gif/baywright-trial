"""The customer-tax page: which customers the collected tax comes from."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import tax_customer


@report_group.command("tax-customer")
@CSV_OPTION
@click.pass_obj
def tax_customer_command(app: AppContext, csv_target: str | None) -> int:
    """Which customers the collected tax comes from, the largest first."""
    found = app.read(tax_customer.by_customer)

    def closing() -> str:
        top, top_share = found[0]
        share_text = percent(top_share)
        return f"{len(found)} customers, the largest is {top.customer} at {share_text}% of the tax"

    return emit_report(
        app,
        headers=("CUSTOMER", "BILLS", "TAX", "SHARE %"),
        rows=[
            [row.customer, str(row.bills), row.tax.format(), percent(share)] for row, share in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [
                {
                    "customer": row.customer,
                    "bills": row.bills,
                    "tax": row.tax.format(),
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
