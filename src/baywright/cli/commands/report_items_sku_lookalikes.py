"""The lookalike-SKU page: two items whose SKUs read the same.

Its own module because the item reports in :mod:`baywright.cli.commands.report_item` already
fill a page; the group object is imported from there so the command sits under ``bay report``
with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import items_sku_lookalikes

EMPTY_HEADERS = ("SHAPE", "SKUS")


@report_group.command("items-sku-lookalikes")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def items_sku_lookalikes_command(app: AppContext, csv_target: str | None) -> int:
    """SKUs two items spell differently, which read the same on a pick list."""
    found = app.read(items_sku_lookalikes.lookalikes)
    rows = [[row.shape, ", ".join(row.skus)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="skus")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "skus": [{"shape": row.shape, "skus": list(row.skus)} for row in found],
            }
        )
        return 0
    if not found:
        emit_line("every SKU reads as its own")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} SKUs read the same as another item's")
    return 0
