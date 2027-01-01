"""
How much of the building came from each supplier.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION, LOT_LIMIT
from baywright.cli.render.report import emit_report
from baywright.store import supplier_share


@report_group.command("supplier-share")
@LOT_LIMIT
@CSV_OPTION
@click.pass_obj
def supplier_share_command(app: AppContext, limit: int | None, csv_target: str | None) -> int:
    """Which suppliers the stock came from, the largest share first."""
    found = app.read(supplier_share.report, limit=limit)
    return emit_report(
        app,
        headers=("SUPPLIER", "LOTS", "SHARE"),
        rows=[[row.supplier, str(row.lots), f"{row.share}%"] for row in found.rows],
        target=csv_target,
        label="suppliers",
        document=lambda: {
            "lots": found.lots,
            "top": found.top,
            "suppliers": [
                {"supplier": row.supplier, "lots": row.lots, "share": row.share}
                for row in found.rows
            ],
        },
        empty="no lot came from a supplier",
        closing=lambda: (
            f"{len(found.rows)} suppliers sent {found.lots} lots, the largest {found.top}%"
        ),
    )
