"""The concentration page: how much of the billed money comes from how few customers."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import concentration


@report_group.command("concentration")
@CSV_OPTION
@click.pass_obj
def concentration_command(app: AppContext, csv_target: str | None) -> int:
    """Each customer's part of the billed money, the largest first."""
    found = app.read(concentration.shares)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} customers, the largest is {top.customer} at {percent(top_share)}%"

    return emit_report(
        app,
        headers=("CUSTOMER", "INVOICES", "BILLED", "SHARE %"),
        rows=[
            [row.customer, str(row.invoices), row.billed.format(), percent(share)]
            for row, share in found
        ],
        target=csv_target,
        label="customers",
        document=lambda: {
            "count": len(found),
            "billed": app.read(concentration.billed).format(),
            "customers": [
                {
                    "customer": row.customer,
                    "invoices": row.invoices,
                    "billed": row.billed.format(),
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
