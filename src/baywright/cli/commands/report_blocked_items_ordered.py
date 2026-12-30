"""The blocked-but-ordered page: blocked items still on live orders.

Its own module because the item reports in :mod:`baywright.cli.commands.report_item` already
fill a page; the group object is imported from there so the command sits under ``bay report``
with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import blocked_items_ordered

EMPTY_HEADERS = ("SKU", "NAME", "ORDERS")


@report_group.command("blocked-items-ordered")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def blocked_items_ordered_command(app: AppContext, csv_target: str | None) -> int:
    """Blocked items still named by a live order, which will fail where nobody expects it."""
    found = app.read(blocked_items_ordered.blocked_on_orders)
    rows = [[row.sku, row.name, str(row.orders)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "items": [
                    {"sku": row.sku, "name": row.name, "orders": row.orders} for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no blocked item is on a live order")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} blocked items are still on live orders")
    return 0
