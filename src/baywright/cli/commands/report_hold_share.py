"""
How much of each supplier's stock is standing under a hold.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, LOT_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import hold_share


@report_group.command("hold-share")
@LOT_LIMIT
@CSV_OPTION
@click.pass_obj
def hold_share_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Which suppliers have stock under a hold, the worst share first."""
    found = app.read(hold_share.report, limit=limit)
    return emit_report(
        app,
        headers=("SUPPLIER", "LOTS", "HELD", "SHARE"),
        rows=[[row.supplier, str(row.lots), str(row.held), f"{row.share}%"] for row in found.rows],
        target=csv_target,
        label="suppliers",
        document=lambda: {
            "lots": found.lots,
            "held": found.held,
            "suppliers": [
                {
                    "supplier": row.supplier,
                    "lots": row.lots,
                    "held": row.held,
                    "share": row.share,
                }
                for row in found.rows
            ],
        },
        empty="no supplier has stock under a hold",
        closing=lambda: f"{found.held} of {found.lots} lots held by {len(found.rows)} suppliers",
    )
