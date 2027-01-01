"""The tax-rate page: which rates were charged and how much money sat at each."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import tax_rate_mix


@report_group.command("tax-rate")
@CSV_OPTION
@click.pass_obj
def tax_rate_command(app: AppContext, csv_target: str | None) -> int:
    """Which tax rates were charged, and how much money sat at each."""
    found = app.read(tax_rate_mix.by_rate)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} rates, most of the tax is at {top.label} ({percent(top_share)}%)"

    return emit_report(
        app,
        headers=("RATE", "BILLS", "NET", "TAX", "SHARE %"),
        rows=[
            [row.label, str(row.bills), row.net.format(), row.tax.format(), percent(share)]
            for row, share in found
        ],
        target=csv_target,
        label="rates",
        document=lambda: {
            "count": len(found),
            "rates": [
                {
                    "rate": row.label,
                    "bills": row.bills,
                    "net": row.net.format(),
                    "tax": row.tax.format(),
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
