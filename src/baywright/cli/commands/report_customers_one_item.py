"""The one-item-customers page: customers the catalogue never reached."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import customers_one_item


@report_group.command("customers-one-item")
@CSV_OPTION
@click.pass_obj
def customers_one_item_command(app: AppContext, csv_target: str | None) -> int:
    """Customers who only ever bought one item, which the catalogue never reached."""
    found = app.read(customers_one_item.customers_with_one_item)
    return emit_report(
        app,
        headers=("CODE", "NAME", "SKU"),
        rows=[[row.code, row.name, row.sku] for row in found],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "customers": [{"code": row.code, "name": row.name, "sku": row.sku} for row in found],
        },
        empty="every customer has bought more than one item",
        closing=lambda: f"{len(found)} customers have only ever bought one item",
    )
