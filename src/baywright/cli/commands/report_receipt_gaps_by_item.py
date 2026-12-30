"""
The item gap page: which items keep disagreeing with their paperwork.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import receipt_gaps_by_item

HEADERS = ("SKU", "LINES", "GAP")


@report_group.command("receipt-gaps-by-item")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=receipt_gaps_by_item.MAX_ROWS,
    show_default=True,
    help="How many receipts to check.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def receipt_gaps_by_item_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Which items' deliveries disagree with their paperwork, the largest gap first."""
    found = app.read(receipt_gaps_by_item.report, limit=limit)
    rows = [[item.sku, str(item.lines), item.gap.format()] for item in found.items]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="items")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found.items:
        emit_line(f"no item disagrees with the ledger on {found.checked} posted receipts")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(f"{len(found.items)} items off, {found.gap.format()} in total")
    return 0
