"""The credit-rate page: how much of each month's billing had to be given back."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, format_cents, percent
from baywright.store import credit_rate


@report_group.command("credit-rate")
@CSV_OPTION
@click.pass_obj
def credit_rate_command(app: AppContext, csv_target: str | None) -> int:
    """How much of each month's billing was credited back."""
    found = app.read(credit_rate.by_month)

    def closing() -> str:
        credited = sum(entry.credited.cents for entry in found)
        return f"{len(found)} months, {format_cents(credited)} credited back across them"

    return emit_report(
        app,
        headers=("MONTH", "BILLED", "CREDITED", "CREDITED %"),
        rows=[
            [entry.month, entry.billed.format(), entry.credited.format(), percent(entry.share)]
            for entry in found
        ],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "months": [
                {
                    "month": entry.month,
                    "billed": entry.billed.format(),
                    "credited": entry.credited.format(),
                    "share_basis_points": entry.share,
                }
                for entry in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
