"""The tax-share page: what part of the tax charged each customer produced."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import customer_tax_share


@report_group.command("customer-tax-share")
@CSV_OPTION
@click.pass_obj
def customer_tax_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of the tax charged each customer's bills produced."""
    found = app.read(customer_tax_share.by_customer)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} customers, {top.customer} is {percent(top_share)}% of the tax"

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
