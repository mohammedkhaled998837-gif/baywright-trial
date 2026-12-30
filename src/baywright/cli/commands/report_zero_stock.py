"""The empty-shelf page: items on the price list with nothing in the building.

Its own module because the stock reports in
:mod:`baywright.cli.commands.report_work` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import zero_stock

ZERO_HEADERS = ("SKU", "NAME", "WAITING ORDERS")


def _row(entry: zero_stock.ZeroStockItem) -> list[str]:
    """One empty item as a row of the page."""
    return [entry.sku, entry.name, str(entry.waiting_orders)]


@report_group.command("zero-stock")
@click.option(
    "--waiting",
    "waiting",
    is_flag=True,
    help="Only the items somebody has already ordered.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def zero_stock_command(app: AppContext, waiting: bool, csv_target: str | None) -> int:
    """Which active items have nothing on hand."""
    found = app.read(zero_stock.report)
    if waiting:
        found = [entry for entry in found if entry.waiting_orders > 0]
    rows = [_row(entry) for entry in found]
    if csv_target is not None:
        return emit_csv(headers=ZERO_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "waiting": sum(1 for entry in found if entry.waiting_orders > 0),
                "items": [
                    {
                        "sku": entry.sku,
                        "name": entry.name,
                        "waiting_orders": entry.waiting_orders,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every active item has something on the shelf")
        return 0
    emit_line(render_table(ZERO_HEADERS, rows))
    waiting_count = sum(1 for entry in found if entry.waiting_orders > 0)
    emit_line(f"{len(found)} empty items, {waiting_count} of them already ordered")
    return 0
