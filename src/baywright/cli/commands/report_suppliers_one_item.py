"""The one-item-suppliers page: suppliers that ever brought one product."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import suppliers_one_item


@report_group.command("suppliers-one-item")
@CSV_OPTION
@click.pass_obj
def suppliers_one_item_command(app: AppContext, csv_target: str | None) -> int:
    """Suppliers whose receipts name one item, which is a relationship on one line."""
    found = app.read(suppliers_one_item.suppliers_with_one_item)
    return emit_report(
        app,
        headers=("CODE", "NAME", "SKU"),
        rows=[[row.code, row.name, row.sku] for row in found],
        target=csv_target,
        label="suppliers",
        document=lambda: {
            "count": len(found),
            "suppliers": [{"code": row.code, "name": row.name, "sku": row.sku} for row in found],
        },
        empty="no supplier delivers a single item",
        closing=lambda: f"{len(found)} suppliers deliver one item only",
    )
