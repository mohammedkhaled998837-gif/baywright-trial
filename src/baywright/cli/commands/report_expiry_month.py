"""The expiry-by-month page: how many units go off in each month."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import expiry_month


@report_group.command("expiry-month")
@CSV_OPTION
@click.pass_obj
def expiry_month_command(app: AppContext, csv_target: str | None) -> int:
    """How many units are due to expire in each month."""
    found = app.read(expiry_month.by_month)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} months, {top.month} carries {percent(top_share)}% of the stock"

    return emit_report(
        app,
        headers=("MONTH", "LOTS", "UNITS", "SHARE %"),
        rows=[[row.month, str(row.lots), str(row.units), percent(share)] for row, share in found],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "months": [
                {
                    "month": row.month,
                    "lots": row.lots,
                    "units": row.units,
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="nothing on the shelves carries an expiry day",
        closing=closing,
    )
