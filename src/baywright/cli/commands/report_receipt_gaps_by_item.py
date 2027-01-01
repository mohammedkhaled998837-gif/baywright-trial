"""
The item gap page: which items keep disagreeing with their paperwork.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, RECEIPT_CHECK_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import receipt_gaps_by_item


@report_group.command("receipt-gaps-by-item")
@RECEIPT_CHECK_LIMIT
@CSV_OPTION
@click.pass_obj
def receipt_gaps_by_item_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Which items' deliveries disagree with their paperwork, the largest gap first."""
    found = app.read(receipt_gaps_by_item.report, limit=limit)
    return emit_report(
        app,
        headers=("SKU", "LINES", "GAP"),
        rows=[[item.sku, str(item.lines), item.gap.format()] for item in found.items],
        target=csv_target,
        label="items",
        document=lambda: {
            "checked": found.checked,
            "gap": found.gap.format(),
            "items": [
                {
                    "sku": item.sku,
                    "lines": item.lines,
                    "gap": item.gap.format(),
                    "short": item.short,
                }
                for item in found.items
            ],
        },
        empty=f"no item disagrees with the ledger on {found.checked} posted receipts",
        closing=lambda: f"{len(found.items)} items off, {found.gap.format()} in total",
    )
