"""The blocked-but-ordered page: blocked items still on live orders."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import blocked_items_ordered


@report_group.command("blocked-items-ordered")
@CSV_OPTION
@click.pass_obj
def blocked_items_ordered_command(app: AppContext, csv_target: str | None) -> int:
    """Blocked items still named by a live order, which will fail where nobody expects it."""
    found = app.read(blocked_items_ordered.blocked_on_orders)
    return emit_report(
        app,
        headers=("SKU", "NAME", "ORDERS"),
        rows=[[row.sku, row.name, str(row.orders)] for row in found],
        target=csv_target,
        label="items",
        document=lambda: {
            "count": len(found),
            "items": [{"sku": row.sku, "name": row.name, "orders": row.orders} for row in found],
        },
        empty="no blocked item is on a live order",
        closing=lambda: f"{len(found)} blocked items are still on live orders",
    )
