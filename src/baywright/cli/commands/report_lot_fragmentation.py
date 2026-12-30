"""The lot-fragmentation page: items spread over too many lots.

Its own module because the lot reports in :mod:`baywright.cli.commands.report_lots` already
fill a page; the group object is imported from there so the command sits under ``bay report``
with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import lot_fragmentation

EMPTY_HEADERS = ("SKU", "LOTS", "UNITS")


@report_group.command("lot-fragmentation")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def lot_fragmentation_command(app: AppContext, csv_target: str | None) -> int:
    """Items whose stock sits in four or more lots, which costs a walk on every pick."""
    found = app.read(lot_fragmentation.fragmented_items)
    rows = [[row.sku, str(row.lots), row.quantity.format()] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "items": [
                    {"sku": row.sku, "lots": row.lots, "quantity": row.quantity.format()}
                    for row in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no item is spread over four lots")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} items are spread over four or more lots")
    return 0
