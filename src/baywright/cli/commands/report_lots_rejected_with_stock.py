"""The stranded-lots page: rejected lots still holding stock.

Its own module because the lot reports in :mod:`baywright.cli.commands.report_lots` already
fill a page; the group object is imported from there so the command sits under ``bay report``
with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import lots_rejected_with_stock

EMPTY_HEADERS = ("LOT", "SKU", "UNITS")


@report_group.command("lots-rejected-with-stock")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def lots_rejected_with_stock_command(app: AppContext, csv_target: str | None) -> int:
    """Rejected lots that still hold stock, which is money with nothing to do."""
    found = app.read(lots_rejected_with_stock.lots_with_stock)
    rows = [[row.code, row.sku, row.quantity.format()] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="lots")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "lots": [
                    {"code": row.code, "sku": row.sku, "quantity": row.quantity.format()}
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no rejected lot still holds stock")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} rejected lots still hold stock")
    return 0
