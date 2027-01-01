"""The customer base: who is new, who came back, and when each relationship started."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import customer_base

MONTH_HEADERS = ("MONTH", "NEW", "RETURNING")
CUSTOMER_HEADERS = ("CUSTOMER", "NAME", "FIRST ORDER", "LAST ORDER", "ORDERS")


@report_group.command("customer-base")
@click.option(
    "--customers",
    "customers",
    is_flag=True,
    help="One line per customer instead of one line per month.",
)
@CSV_OPTION
@click.pass_obj
def customer_base_command(app: AppContext, customers: bool, csv_target: str | None) -> int:
    """Who is new, who came back, and when each relationship started."""
    if customers:
        return _customers(app, csv_target)
    found = app.read(customer_base.monthly)
    rows = [[entry.month, str(entry.new_customers), str(entry.returning)] for entry in found]

    def closing() -> str:
        total_new = sum(entry.new_customers for entry in found)
        return f"{len(found)} months, {total_new} new customers in the book"

    return emit_report(
        app,
        headers=MONTH_HEADERS,
        rows=rows,
        target=csv_target,
        label="months",
        document=lambda: (
            {
                "count": len(found),
                "months": [
                    {
                        "month": entry.month,
                        "new": entry.new_customers,
                        "returning": entry.returning,
                    }
                    for entry in found
                ],
            }
        ),
        empty="no customer has ordered yet",
        closing=closing,
    )


def _customers(app: AppContext, csv_target: str | None) -> int:
    """Every customer with the day their relationship started and the day it last moved."""
    found = app.read(customer_base.ages)
    rows = [
        [
            entry.customer,
            entry.name,
            "" if entry.first_order is None else entry.first_order.isoformat(),
            "" if entry.last_order is None else entry.last_order.isoformat(),
            str(entry.orders),
        ]
        for entry in found
    ]

    def closing() -> str:
        quiet = sum(1 for entry in found if entry.first_order is None)
        return f"{len(found)} customers, {quiet} who have never ordered"

    return emit_report(
        app,
        headers=CUSTOMER_HEADERS,
        rows=rows,
        target=csv_target,
        label="customers",
        document=lambda: (
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": entry.customer,
                        "name": entry.name,
                        "first_order": (
                            None if entry.first_order is None else entry.first_order.isoformat()
                        ),
                        "last_order": (
                            None if entry.last_order is None else entry.last_order.isoformat()
                        ),
                        "orders": entry.orders,
                    }
                    for entry in found
                ],
            }
        ),
        empty="no customer is on the books",
        closing=closing,
    )
