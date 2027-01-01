"""
How much of each supplier's stock was rejected.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, LOT_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import reject_share


@report_group.command("reject-share")
@LOT_LIMIT
@CSV_OPTION
@click.pass_obj
def reject_share_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Which suppliers had stock rejected, the worst share first."""
    found = app.read(reject_share.report, limit=limit)
    return emit_report(
        app,
        headers=("SUPPLIER", "LOTS", "REJECTED", "SHARE"),
        rows=[
            [row.supplier, str(row.lots), str(row.rejected), f"{row.share}%"] for row in found.rows
        ],
        target=csv_target,
        label="suppliers",
        document=lambda: {
            "lots": found.lots,
            "rejected": found.rejected,
            "suppliers": [
                {
                    "supplier": row.supplier,
                    "lots": row.lots,
                    "rejected": row.rejected,
                    "share": row.share,
                }
                for row in found.rows
            ],
        },
        empty="no supplier had stock rejected",
        closing=lambda: (
            f"{found.rejected} of {found.lots} lots rejected by {len(found.rows)} suppliers"
        ),
    )
