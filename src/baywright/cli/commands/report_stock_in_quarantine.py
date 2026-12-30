"""The quarantined-stock page: units nobody trusts yet.

Its own module because the stock reports in :mod:`baywright.cli.commands.report_stock`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import stock_in_quarantine

EMPTY_HEADERS = ("SKU", "UNITS", "PLACES")


@report_group.command("stock-in-quarantine")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def stock_in_quarantine_command(app: AppContext, csv_target: str | None) -> int:
    """Stock held in quarantine, which is money frozen until somebody decides."""
    found = app.read(stock_in_quarantine.stock_held)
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
        emit_line("nothing is held in quarantine")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} items are held in quarantine")
    return 0
