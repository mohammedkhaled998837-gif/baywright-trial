"""
The receipt gap page: posted receipts whose ledger does not match their lines.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import RECEIPT_CHECK_LIMIT, csv_option
from baywright.cli.render.report import emit_report
from baywright.store import receipt_gaps

HEADERS = ("NUMBER", "SKU", "CLAIMED", "MOVED", "GAP")


@report_group.command("receipt-gaps")
@RECEIPT_CHECK_LIMIT
@click.option("--supplier", "supplier", default=None, help="Only this supplier's receipts.")
@csv_option("gaps")
@click.pass_obj
def receipt_gaps_command(
    app: AppContext, limit: int | None, supplier: str | None, csv_target: str | None
) -> int:
    """Posted receipts whose ledger moved something other than what their lines claim."""
    found = app.read(receipt_gaps.report, limit=limit, supplier=supplier)
    return emit_report(
        app,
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
        document=lambda: (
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
        ),
        empty=f"every one of the {found.checked} posted receipts matches its lines",
        closing=lambda: (
            f"{len(found.gaps)} gaps on {found.checked} posted receipts, {found.short} short"
        ),
    )
