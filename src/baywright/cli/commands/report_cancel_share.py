"""
Which customers keep cancelling their orders.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import cancel_share

HEADERS = ("CUSTOMER", "ORDERS", "CANCELLED", "SHARE")


@report_group.command("cancel-share")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=cancel_share.MAX_ROWS,
    show_default=True,
    help="How many orders and partners to read.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def cancel_share_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Which customers cancelled orders, the worst share first."""
    found = app.read(cancel_share.report, limit=limit)
    rows = [
        [row.customer, str(row.orders), str(row.cancelled), f"{row.share}%"] for row in found.rows
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found.rows:
        emit_line("no customer cancelled an order")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{found.cancelled} of {found.orders} orders cancelled by {len(found.rows)} customers"
    )
    return 0
