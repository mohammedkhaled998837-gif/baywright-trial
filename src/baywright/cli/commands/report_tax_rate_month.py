"""The tax-rate-by-month page: which rate each month was billed at."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import tax_rate_month


@report_group.command("tax-rate-month")
@CSV_OPTION
@click.pass_obj
def tax_rate_month_command(app: AppContext, csv_target: str | None) -> int:
    """Which tax rate each month was billed at, and what tax it produced."""
    found = app.read(tax_rate_month.by_month)

    def closing() -> str:
        seen = app.read(tax_rate_month.rates)
        return (
            f"{len(found)} rows over {len(seen)} rates, from {seen[0] / 100:.2f}% to "
            f"{seen[-1] / 100:.2f}%"
        )

    return emit_report(
        app,
        headers=("MONTH", "RATE %", "BILLS", "TAX"),
        rows=[[row.month, row.percent, str(row.bills), row.tax.format()] for row in found],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "months": [
                {
                    "month": row.month,
                    "basis_points": row.basis_points,
                    "percent": row.percent,
                    "bills": row.bills,
                    "tax": row.tax.format(),
                }
                for row in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
