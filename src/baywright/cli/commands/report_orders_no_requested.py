"""The undated-orders page: open orders nobody gave a date.

Its own module because the order reports in :mod:`baywright.cli.commands.report_orders`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import orders_no_requested

EMPTY_HEADERS = ("ORDER", "CUSTOMER", "OPENED", "DAYS OPEN")


@report_group.command("orders-no-requested")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to count the waiting by, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def orders_no_requested_command(app: AppContext, as_of: str | None, csv_target: str | None) -> int:
    """Open orders with no requested date, which is work with no deadline."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(orders_no_requested.orders_without_a_date, as_of=day)
    rows = [
        [row.number, row.customer, row.opened_on.isoformat(), str(row.days_open)] for row in found
    ]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="orders")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found:
        emit_line("every open order has a requested date")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(
        f"{len(found)} open orders have no requested date, "
        f"the oldest open {max(row.days_open for row in found)} days"
    )
    return 0
