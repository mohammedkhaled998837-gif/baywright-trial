"""
Which suppliers' deliveries keep being cancelled.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, RECEIPT_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import receipt_cancel_share


@report_group.command("receipt-cancel-share")
@RECEIPT_LIMIT
@CSV_OPTION
@click.pass_obj
def receipt_cancel_share_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Which suppliers' receipts were cancelled, the worst share first."""
    found = app.read(receipt_cancel_share.report, limit=limit)
    return emit_report(
        app,
        headers=("SUPPLIER", "RECEIPTS", "CANCELLED", "SHARE"),
        rows=[
            [row.supplier, str(row.receipts), str(row.cancelled), f"{row.share}%"]
            for row in found.rows
        ],
        target=csv_target,
        label="suppliers",
        document=lambda: {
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
        },
        empty="no supplier cancelled a receipt",
        closing=lambda: (
            f"{found.cancelled} of {found.receipts} receipts cancelled "
            f"by {len(found.rows)} suppliers"
        ),
    )
