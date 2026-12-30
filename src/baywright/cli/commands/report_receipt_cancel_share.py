"""
Which suppliers' deliveries keep being cancelled.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import receipt_cancel_share

HEADERS = ("SUPPLIER", "RECEIPTS", "CANCELLED", "SHARE")


@report_group.command("receipt-cancel-share")
@click.option(
    "--limit",
    "limit",
    type=int,
    default=receipt_cancel_share.MAX_ROWS,
    show_default=True,
    help="How many receipts and partners to read.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def receipt_cancel_share_command(app: AppContext, limit: int, csv_target: str | None) -> int:
    """Which suppliers' receipts were cancelled, the worst share first."""
    found = app.read(receipt_cancel_share.report, limit=limit)
    rows = [
        [row.supplier, str(row.receipts), str(row.cancelled), f"{row.share}%"] for row in found.rows
    ]
    if csv_target is not None:
        return emit_csv(headers=HEADERS, rows=rows, target=csv_target, label="suppliers")
    if app.json_output:
        emit_json(
            {
                "receipts": found.receipts,
                "cancelled": found.cancelled,
                "suppliers": [
                    {
                        "supplier": row.supplier,
                        "receipts": row.receipts,
                        "cancelled": row.cancelled,
                        "share": row.share,
                    }
                    for row in found.rows
                ],
            }
        )
        return 0
    if not found.rows:
        emit_line("no supplier cancelled a receipt")
        return 0
    emit_line(render_table(HEADERS, rows))
    emit_line(
        f"{found.cancelled} of {found.receipts} receipts cancelled by {len(found.rows)} suppliers"
    )
    return 0
