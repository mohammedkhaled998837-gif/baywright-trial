"""
The receipt gap page: posted receipts whose ledger does not match their lines.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import receipt_gaps

HEADERS = ("NUMBER", "SKU", "CLAIMED", "MOVED", "GAP")


@report_group.command("receipt-gaps")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=receipt_gaps.MAX_ROWS,
    show_default=True,
    help="How many receipts to check.",
)
@click.option("--supplier", "supplier", default=None, help="Only this supplier's receipts.")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the gaps as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def receipt_gaps_command(
    app: AppContext, limit: int, supplier: str | None, csv_target: str | None
) -> int:
    """Posted receipts whose ledger moved something other than what their lines claim."""
    found = app.read(receipt_gaps.report, limit=limit, supplier=supplier)
    if csv_target is not None:
        return emit_csv(
            headers=HEADERS,
            rows=[
                [
                    gap.number,
                    gap.sku,
                    gap.claimed.format(),
                    gap.moved.format(),
                    gap.gap.format(),
                ]
                for gap in found.gaps
            ],
            target=csv_target,
            label="gaps",
        )
    if app.json_output:
        emit_json(
            {
                "checked": found.checked,
                "short": found.short,
                "gaps": [
                    {
                        "number": gap.number,
                        "sku": gap.sku,
                        "claimed": gap.claimed.format(),
                        "moved": gap.moved.format(),
                        "gap": gap.gap.format(),
                    }
                    for gap in found.gaps
                ],
            }
        )
        return 0
    if not found.gaps:
        emit_line(f"every one of the {found.checked} posted receipts matches its lines")
        return 0
    rows = [
        [gap.number, gap.sku, gap.claimed.format(), gap.moved.format(), gap.gap.format()]
        for gap in found.gaps
    ]
    emit_line(render_table(HEADERS, rows))
    emit_line(f"{len(found.gaps)} gaps on {found.checked} posted receipts, {found.short} short")
    return 0
