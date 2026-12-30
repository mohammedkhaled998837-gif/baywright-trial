"""The blocked-stock page: what may not be sold and is still on the shelf.

Its own module because the stock reports in
:mod:`baywright.cli.commands.report_work` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.quantity import Quantity
from baywright.store import blocked_stock

BLOCKED_HEADERS = ("SKU", "NAME", "STATUS", "QUANTITY", "LOCATIONS")


def _row(entry: blocked_stock.BlockedStock) -> list[str]:
    """One blocked item as a row of the page."""
    return [entry.sku, entry.name, entry.status, entry.quantity.format(), str(entry.locations)]


@report_group.command("blocked-stock")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def blocked_stock_command(app: AppContext, csv_target: str | None) -> int:
    """What may not be sold and is still taking up the shelf."""
    found = app.read(blocked_stock.report)
    rows = [_row(entry) for entry in found]
    if csv_target is not None:
        return emit_csv(headers=BLOCKED_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "quantity": Quantity(sum(entry.quantity.milli for entry in found)).format(),
                "items": [
                    {
                        "sku": entry.sku,
                        "name": entry.name,
                        "status": entry.status,
                        "quantity": entry.quantity.format(),
                        "locations": entry.locations,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no blocked or archived item is holding stock")
        return 0
    emit_line(render_table(BLOCKED_HEADERS, rows))
    total = Quantity(sum(entry.quantity.milli for entry in found))
    emit_line(f"{len(found)} items that may not be sold, {total.format()} on the shelf")
    return 0
