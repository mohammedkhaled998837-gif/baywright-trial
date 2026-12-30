"""The blocked-with-stock page: blocked items whose lots are still available.

Its own module because the item reports in :mod:`baywright.cli.commands.report_item` already
fill a page; the group object is imported from there so the command sits under ``bay report``
with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import items_blocked_with_lots

EMPTY_HEADERS = ("SKU", "LOTS", "UNITS")


@report_group.command("items-blocked-with-lots")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def items_blocked_with_lots_command(app: AppContext, csv_target: str | None) -> int:
    """Blocked items whose lots still hold units, which nobody can buy and nothing writes off."""
    found = app.read(items_blocked_with_lots.blocked_with_lots)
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
        emit_line("no blocked item still holds stock")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} blocked items still hold stock")
    return 0
