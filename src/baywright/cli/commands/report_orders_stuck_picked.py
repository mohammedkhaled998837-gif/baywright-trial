"""The stuck-picked page: orders picked and never shipped."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import orders_stuck_picked


@report_group.command("orders-stuck-picked")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to count the waiting by, YYYY-MM-DD. Default: today.",
)
@CSV_OPTION
@click.pass_obj
def orders_stuck_picked_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """Orders picked and never shipped, whose stock is set aside and going nowhere."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(orders_stuck_picked.stuck_orders, as_of=day)
    return emit_report(
        app,
        headers=("ORDER", "CUSTOMER", "LAST MOVED", "DAYS STUCK"),
        rows=[
            [row.number, row.customer, row.last_moved_on.isoformat(), str(row.days_stuck)]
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
                    "last_moved": row.last_moved_on.isoformat(),
                    "days_stuck": row.days_stuck,
                }
                for row in found
            ],
        },
        empty="no picked order is waiting to ship",
        closing=lambda: (
            f"{len(found)} picked orders are waiting to ship, "
            f"the longest {max(row.days_stuck for row in found)} days"
        ),
    )
