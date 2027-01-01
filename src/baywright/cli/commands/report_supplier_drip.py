"""The dribs page: suppliers delivering in pieces."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import supplier_drip


@report_group.command("supplier-drip")
@CSV_OPTION
@click.pass_obj
def supplier_drip_command(app: AppContext, csv_target: str | None) -> int:
    """Suppliers with three or more deliveries this week, which is receiving nobody ordered."""
    found = app.read(supplier_drip.dripping_suppliers)
    return emit_report(
        app,
        headers=("SUPPLIER", "DELIVERIES"),
        rows=[[row.code, str(row.deliveries)] for row in found],
        target=csv_target,
        label="suppliers",
        document=lambda: {
            "count": len(found),
            "suppliers": [{"code": row.code, "deliveries": row.deliveries} for row in found],
        },
        empty="no supplier is delivering in pieces this week",
        closing=lambda: f"{len(found)} suppliers are delivering in pieces this week",
    )
