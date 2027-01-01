"""The tax-month page: the tax the warehouse collected, month by month."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, format_cents, percent
from baywright.store import tax_month


@report_group.command("tax-month")
@CSV_OPTION
@click.pass_obj
def tax_month_command(app: AppContext, csv_target: str | None) -> int:
    """What each month billed before tax, the tax on it, and the total."""
    found = app.read(tax_month.by_month)

    def closing() -> str:
        tax = sum(entry.tax.cents for entry in found)
        return f"{len(found)} months, {format_cents(tax)} collected in tax"

    return emit_report(
        app,
        headers=("MONTH", "BILLS", "NET", "TAX", "TOTAL", "RATE %"),
        rows=[
            [
                entry.month,
                str(entry.bills),
                entry.net.format(),
                entry.tax.format(),
                entry.total.format(),
                percent(entry.rate),
            ]
            for entry in found
        ],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "tax": app.read(tax_month.total).format(),
            "months": [
                {
                    "month": entry.month,
                    "bills": entry.bills,
                    "net": entry.net.format(),
                    "tax": entry.tax.format(),
                    "total": entry.total.format(),
                    "rate_basis_points": entry.rate,
                }
                for entry in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
