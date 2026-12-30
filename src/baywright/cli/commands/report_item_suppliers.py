"""
Which suppliers each item has actually come from.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import item_suppliers

HEADERS = ("SKU", "SUPPLIERS", "LOTS", "LARGEST")


@report_group.command("item-suppliers")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=item_suppliers.MAX_ROWS,
    show_default=True,
    help="How many lots and items to read.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def item_suppliers_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Which items come from one supplier only, the most single-sourced first."""
    found = app.read(item_suppliers.report, limit=limit)
    rows = [[row.sku, str(row.suppliers), str(row.lots), str(row.largest)] for row in found.rows]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
                "single": found.single,
                "items": [
                    {
                        "sku": row.sku,
                        "suppliers": row.suppliers,
                        "lots": row.lots,
                        "largest": row.largest,
                    }
                    for row in found.rows
                ],
            }
        )
        return 0
    if not found.rows:
        emit_line("no item came from a supplier")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(f"{len(found.rows)} items, {found.single} of them from one supplier only")
    return 0
