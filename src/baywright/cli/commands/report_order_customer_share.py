"""The order-share page: what part of the order book each customer is.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import order_customer_share

ORDER_HEADERS = ("CUSTOMER", "ORDERS", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("order-customer-share")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def order_customer_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of the order book each customer is."""
    found = app.read(order_customer_share.by_customer)
    rows = [[row.customer, str(row.orders), _percent(share)] for row, share in found]
    if csv_target is not None:
        return emit_csv(headers=ORDER_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": row.customer,
                        "orders": row.orders,
                        "share_basis_points": share,
                    }
                    for row, share in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no order has been created yet")
        return 0
    emit_line(render_table(ORDER_HEADERS, rows))
    top, top_share = found[0]
    emit_line(f"{len(found)} customers, {top.customer} is {_percent(top_share)}% of the book")
    return 0
