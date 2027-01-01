"""
Which customers keep cancelling their orders.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, ORDER_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import cancel_share


@report_group.command("cancel-share")
@ORDER_LIMIT
@CSV_OPTION
@click.pass_obj
def cancel_share_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Which customers cancelled orders, the worst share first."""
    found = app.read(cancel_share.report, limit=limit)
    return emit_report(
        app,
        headers=("CUSTOMER", "ORDERS", "CANCELLED", "SHARE"),
        rows=[
            [row.customer, str(row.orders), str(row.cancelled), f"{row.share}%"]
            for row in found.rows
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
            "orders": found.orders,
            "cancelled": found.cancelled,
            "customers": [
                {
                    "customer": row.customer,
                    "orders": row.orders,
                    "cancelled": row.cancelled,
                    "share": row.share,
                }
                for row in found.rows
            ],
        },
        empty="no customer cancelled an order",
        closing=lambda: (
            f"{found.cancelled} of {found.orders} orders cancelled by {len(found.rows)} customers"
        ),
    )
