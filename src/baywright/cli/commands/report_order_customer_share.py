"""The order-share page: what part of the order book each customer is."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import order_customer_share


@report_group.command("order-customer-share")
@CSV_OPTION
@click.pass_obj
def order_customer_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of the order book each customer is."""
    found = app.read(order_customer_share.by_customer)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} customers, {top.customer} is {percent(top_share)}% of the book"

    return emit_report(
        app,
        headers=("CUSTOMER", "ORDERS", "SHARE %"),
        rows=[[row.customer, str(row.orders), percent(share)] for row, share in found],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [
                {
                    "customer": row.customer,
                    "orders": row.orders,
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no order has been created yet",
        closing=closing,
    )
