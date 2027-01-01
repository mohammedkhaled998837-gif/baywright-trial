"""The empty-shelf page: items on the price list with nothing in the building."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import zero_stock


def _row(entry: zero_stock.ZeroStockItem) -> list[str]:
    """One empty item as a row of the page."""
    return [entry.sku, entry.name, str(entry.waiting_orders)]


@report_group.command("zero-stock")
@click.option(
    "--waiting",
    "waiting",
    is_flag=True,
    help="Only the items somebody has already ordered.",
)
@CSV_OPTION
@click.pass_obj
def zero_stock_command(app: AppContext, waiting: bool, csv_target: str | None) -> int:
    """Which active items have nothing on hand."""
    found = app.read(zero_stock.report)
    if waiting:
        found = [entry for entry in found if entry.waiting_orders > 0]

    def closing() -> str:
        waiting_count = sum(1 for entry in found if entry.waiting_orders > 0)
        return f"{len(found)} empty items, {waiting_count} of them already ordered"

    return emit_report(
        app,
        headers=("SKU", "NAME", "WAITING ORDERS"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="items",
        document=lambda: {
            "count": len(found),
            "waiting": sum(1 for entry in found if entry.waiting_orders > 0),
            "items": [
                {
                    "sku": entry.sku,
                    "name": entry.name,
                    "waiting_orders": entry.waiting_orders,
                }
                for entry in found
            ],
        },
        empty="every active item has something on the shelf",
        closing=closing,
    )
