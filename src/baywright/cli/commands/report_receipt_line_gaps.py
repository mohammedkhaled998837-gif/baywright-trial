"""
The line gap page: posted receipt lines whose own movement is off.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import receipt_line_gaps

HEADERS = ("NUMBER", "LINE", "SKU", "LOT", "CLAIMED", "MOVED", "GAP")


@report_group.command("receipt-line-gaps")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=receipt_line_gaps.MAX_ROWS,
    show_default=True,
    help="How many receipts to check.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the lines as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def receipt_line_gaps_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Posted receipt lines whose own stock movement is not what the line claims."""
    found = app.read(receipt_line_gaps.report, limit=limit)
    rows = [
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
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="lines")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found.gaps:
        emit_line(f"every one of the {found.lines_checked} posted lines carries its own movement")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{len(found.gaps)} lines off on {found.lines_checked} posted lines, {found.short} short"
    )
    return 0
