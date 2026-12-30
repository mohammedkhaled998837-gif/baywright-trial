"""The several-orders page: customers with more than one order waiting.

Its own module because the order reports in :mod:`baywright.cli.commands.report_orders`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import orders_same_customer_open

EMPTY_HEADERS = ("CUSTOMER", "ORDERS", "NUMBERS")


@report_group.command("orders-same-customer-open")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def orders_same_customer_open_command(app: AppContext, csv_target: str | None) -> int:
    """Customers with several orders waiting, which is several walks for one delivery."""
    found = app.read(orders_same_customer_open.customers_with_several_orders)
    rows = [[row.code, str(row.orders), row.numbers] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {"code": row.code, "orders": row.orders, "numbers": row.numbers}
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no customer has more than one order waiting")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} customers have more than one order waiting")
    return 0
