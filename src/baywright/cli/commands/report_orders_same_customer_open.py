"""The several-orders page: customers with more than one order waiting."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import orders_same_customer_open


@report_group.command("orders-same-customer-open")
@CSV_OPTION
@click.pass_obj
def orders_same_customer_open_command(app: AppContext, csv_target: str | None) -> int:
    """Customers with several orders waiting, which is several walks for one delivery."""
    found = app.read(orders_same_customer_open.customers_with_several_orders)
    return emit_report(
        app,
        headers=("CUSTOMER", "ORDERS", "NUMBERS"),
        rows=[[row.code, str(row.orders), row.numbers] for row in found],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [
                {"code": row.code, "orders": row.orders, "numbers": row.numbers} for row in found
            ],
        },
        empty="no customer has more than one order waiting",
        closing=lambda: f"{len(found)} customers have more than one order waiting",
    )
