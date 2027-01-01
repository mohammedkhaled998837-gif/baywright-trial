"""The blocked-with-stock page: blocked items whose lots are still available."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import items_blocked_with_lots


@report_group.command("items-blocked-with-lots")
@CSV_OPTION
@click.pass_obj
def items_blocked_with_lots_command(app: AppContext, csv_target: str | None) -> int:
    """Blocked items whose lots still hold units, which nobody can buy and nothing writes off."""
    found = app.read(items_blocked_with_lots.blocked_with_lots)
    return emit_report(
        app,
        headers=("SKU", "LOTS", "UNITS"),
        rows=[[row.sku, str(row.lots), row.quantity.format()] for row in found],
        target=csv_target,
        label="items",
        document=lambda: {
            "count": len(found),
            "items": [
                {"sku": row.sku, "lots": row.lots, "quantity": row.quantity.format()}
                for row in found
            ],
        },
        empty="no blocked item still holds stock",
        closing=lambda: f"{len(found)} blocked items still hold stock",
    )
