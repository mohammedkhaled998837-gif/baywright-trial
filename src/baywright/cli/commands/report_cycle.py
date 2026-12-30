"""The order-cycle page: how long a customer's orders waited before they shipped.

Its own module because the work reports in
:mod:`baywright.cli.commands.report_work` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import cycle

CYCLE_HEADERS = ("CUSTOMER", "ORDERS", "AVERAGE DAYS", "WORST DAYS")
ORDER_HEADERS = ("ORDER", "CUSTOMER", "TAKEN", "SHIPPED", "DAYS")


@report_group.command("cycle")
@click.option(
    "--by-customer",
    "by_customer",
    is_flag=True,
    help="One line per customer instead of one line per order.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def cycle_command(app: AppContext, by_customer: bool, csv_target: str | None) -> int:
    """How long orders waited in the building before they shipped."""
    if by_customer:
        return _by_customer(app, csv_target)
    found = app.read(cycle.rows)
    rows = [
        [
            entry.number,
            entry.customer,
            entry.taken_on.isoformat(),
            entry.shipped_on.isoformat(),
            str(entry.days),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=ORDER_HEADERS, rows=rows, target=csv_target, label="orders")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "orders": [
                    {
                        "order": entry.number,
                        "customer": entry.customer,
                        "taken": entry.taken_on.isoformat(),
                        "shipped": entry.shipped_on.isoformat(),
                        "days": entry.days,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no order has shipped yet")
        return 0
    emit_line(render_table(ORDER_HEADERS, rows))
    slowest = max(found, key=lambda entry: entry.days)
    emit_line(f"{len(found)} orders, the slowest was {slowest.number} at {slowest.days} days")
    return 0


def _by_customer(app: AppContext, csv_target: str | None) -> int:
    """The same orders, one line per customer, the slowest first."""
    found = app.read(cycle.by_customer)
    rows = [
        [entry.customer, str(entry.orders), str(entry.days), str(entry.worst_days)]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=CYCLE_HEADERS, rows=rows, target=csv_target, label="customers")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "customers": [
                    {
                        "customer": entry.customer,
                        "orders": entry.orders,
                        "average_days": entry.days,
                        "worst_days": entry.worst_days,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no order has shipped yet")
        return 0
    emit_line(render_table(CYCLE_HEADERS, rows))
    emit_line(f"{len(found)} customers, the slowest averages {found[0].days} days")
    return 0
