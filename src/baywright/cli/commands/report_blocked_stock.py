"""The blocked-stock page: what may not be sold and is still on the shelf."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.quantity import Quantity
from baywright.store import blocked_stock


def _row(entry: blocked_stock.BlockedStock) -> list[str]:
    """One blocked item as a row of the page."""
    return [entry.sku, entry.name, entry.status, entry.quantity.format(), str(entry.locations)]


@report_group.command("blocked-stock")
@CSV_OPTION
@click.pass_obj
def blocked_stock_command(app: AppContext, csv_target: str | None) -> int:
    """What may not be sold and is still taking up the shelf."""
    found = app.read(blocked_stock.report)

    def closing() -> str:
        total = Quantity(sum(entry.quantity.milli for entry in found))
        return f"{len(found)} items that may not be sold, {total.format()} on the shelf"

    return emit_report(
        app,
        headers=("SKU", "NAME", "STATUS", "QUANTITY", "LOCATIONS"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="items",
        document=lambda: {
            "count": len(found),
            "quantity": Quantity(sum(entry.quantity.milli for entry in found)).format(),
            "items": [
                {
                    "sku": entry.sku,
                    "name": entry.name,
                    "status": entry.status,
                    "quantity": entry.quantity.format(),
                    "locations": entry.locations,
                }
                for entry in found
            ],
        },
        empty="no blocked or archived item is holding stock",
        closing=closing,
    )
