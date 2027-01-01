"""
The line gap page: posted receipt lines whose own movement is off.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import RECEIPT_CHECK_LIMIT, csv_option
from baywright.cli.render.report import emit_report
from baywright.store import receipt_line_gaps


@report_group.command("receipt-line-gaps")
@RECEIPT_CHECK_LIMIT
@csv_option("lines")
@click.pass_obj
def receipt_line_gaps_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Posted receipt lines whose own stock movement is not what the line claims."""
    found = app.read(receipt_line_gaps.report, limit=limit)
    return emit_report(
        app,
        headers=("NUMBER", "LINE", "SKU", "LOT", "CLAIMED", "MOVED", "GAP"),
        rows=[
            [
                gap.number,
                str(gap.line_no),
                gap.sku,
                gap.lot_code or "-",
                gap.claimed.format(),
                gap.moved.format(),
                gap.gap.format(),
            ]
            for gap in found.gaps
        ],
        target=csv_target,
        label="lines",
        document=lambda: {
            "checked": found.lines_checked,
            "short": found.short,
            "lines": [
                {
                    "number": gap.number,
                    "line_no": gap.line_no,
                    "sku": gap.sku,
                    "lot": gap.lot_code,
                    "claimed": gap.claimed.format(),
                    "moved": gap.moved.format(),
                    "gap": gap.gap.format(),
                }
                for gap in found.gaps
            ],
        },
        empty=f"every one of the {found.lines_checked} posted lines carries its own movement",
        closing=lambda: (
            f"{len(found.gaps)} lines off on {found.lines_checked} posted lines, "
            f"{found.short} short"
        ),
    )
