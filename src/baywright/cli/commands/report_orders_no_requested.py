"""The undated-orders page: open orders nobody gave a date."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import orders_no_requested


@report_group.command("orders-no-requested")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to count the waiting by, YYYY-MM-DD. Default: today.",
)
@CSV_OPTION
@click.pass_obj
def orders_no_requested_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """Open orders with no requested date, which is work with no deadline."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(orders_no_requested.orders_without_a_date, as_of=day)
    return emit_report(
        app,
        headers=("ORDER", "CUSTOMER", "OPENED", "DAYS OPEN"),
        rows=[
            [row.number, row.customer, row.opened_on.isoformat(), str(row.days_open)]
            for row in found
        ],
        target=csv_target,
        label="orders",
        document=lambda: {
            "count": len(found),
            "orders": [
                {
                    "number": row.number,
                    "customer": row.customer,
                    "opened": row.opened_on.isoformat(),
                    "days_open": row.days_open,
                }
                for row in found
            ],
        },
        empty="every open order has a requested date",
        closing=lambda: (
            f"{len(found)} open orders have no requested date, "
            f"the oldest open {max(row.days_open for row in found)} days"
        ),
    )
