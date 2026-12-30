"""The customer base: who is new, who came back, and when each relationship started.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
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
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def customer_base_command(app: AppContext, customers: bool, csv_target: str | None) -> int:
    """Who is new, who came back, and when each relationship started."""
    if customers:
        return _customers(app, csv_target)
    found = app.read(customer_base.monthly)
    rows = [[entry.month, str(entry.new_customers), str(entry.returning)] for entry in found]
    if csv_target is not None:
        return emit_csv(headers=MONTH_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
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
        )
        return 0
    if not found:
        emit_line("no customer has ordered yet")
        return 0
    emit_line(render_table(MONTH_HEADERS, rows))
    total_new = sum(entry.new_customers for entry in found)
    emit_line(f"{len(found)} months, {total_new} new customers in the book")
    return 0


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
    if csv_target is not None:
        return emit_csv(headers=CUSTOMER_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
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
        )
        return 0
    if not found:
        emit_line("no customer is on the books")
        return 0
    emit_line(render_table(CUSTOMER_HEADERS, rows))
    quiet = sum(1 for entry in found if entry.first_order is None)
    emit_line(f"{len(found)} customers, {quiet} who have never ordered")
    return 0
