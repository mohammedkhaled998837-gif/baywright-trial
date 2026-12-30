"""The no-reorder-point page: stocked items nobody set a reorder point for.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import items_no_reorder

POINT_HEADERS = ("SKU", "UNITS")


@report_group.command("items-no-reorder")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def items_no_reorder_command(app: AppContext, csv_target: str | None) -> int:
    """Items holding stock that nobody set a reorder point for."""
    found = app.read(items_no_reorder.stocked_items)
    rows = [[row.sku, str(row.units)] for row in found]
    if csv_target is not None:
        return emit_csv(headers=POINT_HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "items": [{"sku": row.sku, "units": row.units} for row in found],
            }
        )
        return 0
    if not found:
        emit_line("every stocked item has a reorder point")
        return 0
    emit_line(render_table(POINT_HEADERS, rows))
    top = found[0]
    emit_line(f"{len(found)} stocked items have no reorder point, {top.sku} holds {top.units}")
    return 0
