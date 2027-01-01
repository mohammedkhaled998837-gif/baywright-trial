"""
Which suppliers each item has actually come from.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, LOT_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import item_suppliers


@report_group.command("item-suppliers")
@LOT_LIMIT
@CSV_OPTION
@click.pass_obj
def item_suppliers_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Which items come from one supplier only, the most single-sourced first."""
    found = app.read(item_suppliers.report, limit=limit)
    return emit_report(
        app,
        headers=("SKU", "SUPPLIERS", "LOTS", "LARGEST"),
        rows=[[row.sku, str(row.suppliers), str(row.lots), str(row.largest)] for row in found.rows],
        target=csv_target,
        label="items",
        document=lambda: {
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
        },
        empty="no item came from a supplier",
        closing=lambda: f"{len(found.rows)} items, {found.single} of them from one supplier only",
    )
