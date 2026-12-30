"""The negative-stock page: items the ledger says are holding less than nothing.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import negative_stock

NEGATIVE_HEADERS = ("SKU", "UNITS", "PLACES")


@report_group.command("negative-stock")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def negative_stock_command(app: AppContext, csv_target: str | None) -> int:
    """Items the shelf ledger says are holding less than nothing."""
    found = app.read(negative_stock.items_below_zero)
    rows = [[row.sku, str(row.units), str(row.places)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=NEGATIVE_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "items": [
                    {"sku": row.sku, "units": row.units, "places": row.places} for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no item is holding less than nothing")
        return 0
    emit_line(render_table(NEGATIVE_HEADERS, rows))
    worst = found[0]
    emit_line(f"{len(found)} items are negative, {worst.sku} by {abs(worst.units)} units")
    return 0
