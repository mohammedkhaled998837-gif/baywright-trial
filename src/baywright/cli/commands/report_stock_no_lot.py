"""The lot-less-stock page: units on a shelf that belong to no lot.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import stock_no_lot

LOTLESS_HEADERS = ("SKU", "UNITS", "ROWS")


@report_group.command("stock-no-lot")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def stock_no_lot_command(app: AppContext, csv_target: str | None) -> int:
    """Units on a shelf that belong to no lot, so nothing about them can be traced."""
    found = app.read(stock_no_lot.rows)
    rows = [[row.sku, str(row.units), str(row.places)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=LOTLESS_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "items": [
                    {"sku": row.sku, "units": row.units, "rows": row.places} for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every unit on the shelves belongs to a lot")
        return 0
    emit_line(render_table(LOTLESS_HEADERS, rows))
    top = found[0]
    emit_line(f"{len(found)} items hold lot-less stock, {top.sku} with {top.units} units")
    return 0
