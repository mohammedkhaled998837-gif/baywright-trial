"""The last-unit page: items holding exactly one unit.

Its own module because the stock reports in :mod:`baywright.cli.commands.report_stock` already
fill a page; the group object is imported from there so the command sits under ``bay report``
with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import stock_single_unit

EMPTY_HEADERS = ("SKU", "UNITS", "PLACES")


@report_group.command("stock-single-unit")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def stock_single_unit_command(app: AppContext, csv_target: str | None) -> int:
    """Items down to one unit, which fill a slot and can never fill an order."""
    found = app.read(stock_single_unit.items_with_one_unit)
    rows = [[row.sku, row.quantity.format(), str(row.places)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="stock")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "stock": [
                    {"sku": row.sku, "quantity": row.quantity.format(), "places": row.places}
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no item is down to one unit")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} items are down to one unit")
    return 0
