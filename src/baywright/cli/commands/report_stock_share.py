"""The stock-share page: what part of the units on the shelves belongs to each item."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import stock_share


@report_group.command("stock-share")
@CSV_OPTION
@click.pass_obj
def stock_share_command(app: AppContext, csv_target: str | None) -> int:
    """What part of the units on the shelves belongs to each item."""
    found = app.read(stock_share.by_item)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} items, {top.sku} holds {percent(top_share)}% of the units"

    return emit_report(
        app,
        headers=("SKU", "UNITS", "SHARE %"),
        rows=[[row.sku, str(row.units), percent(share)] for row, share in found],
        target=csv_target,
        label="items",
        document=lambda: {
            "count": len(found),
            "items": [
                {
                    "sku": row.sku,
                    "units": row.units,
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="nothing is on the shelves",
        closing=closing,
    )
