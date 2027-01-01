"""The order-cycle page: how long a customer's orders waited before they shipped."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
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
@CSV_OPTION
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

    def closing() -> str:
        slowest = max(found, key=lambda entry: entry.days)
        return f"{len(found)} orders, the slowest was {slowest.number} at {slowest.days} days"

    return emit_report(
        app,
        headers=ORDER_HEADERS,
        rows=rows,
        target=csv_target,
        label="orders",
        document=lambda: (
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
        ),
        empty="no order has shipped yet",
        closing=closing,
    )


def _by_customer(app: AppContext, csv_target: str | None) -> int:
    """The same orders, one line per customer, the slowest first."""
    found = app.read(cycle.by_customer)
    rows = [
        [entry.customer, str(entry.orders), str(entry.days), str(entry.worst_days)]
        for entry in found
    ]

    def closing() -> str:
        return f"{len(found)} customers, the slowest averages {found[0].days} days"

    return emit_report(
        app,
        headers=CYCLE_HEADERS,
        rows=rows,
        target=csv_target,
        label="customers",
        document=lambda: (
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
        ),
        empty="no order has shipped yet",
        closing=closing,
    )
