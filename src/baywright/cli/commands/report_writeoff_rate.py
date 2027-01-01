"""The write-off-rate page: how much of each month's billing was given up on."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, format_cents, percent
from baywright.store import writeoff_rate


@report_group.command("writeoff-rate")
@CSV_OPTION
@click.pass_obj
def writeoff_rate_command(app: AppContext, csv_target: str | None) -> int:
    """How much of each month's billing was written off."""
    found = app.read(writeoff_rate.by_month)

    def closing() -> str:
        given_up = sum(entry.given_up.cents for entry in found)
        return f"{len(found)} months, {format_cents(given_up)} given up across them"

    return emit_report(
        app,
        headers=("MONTH", "BILLED", "GIVEN UP", "GIVEN UP %"),
        rows=[
            [entry.month, entry.billed.format(), entry.given_up.format(), percent(entry.share)]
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
                    "given_up": entry.given_up.format(),
                    "share_basis_points": entry.share,
                }
                for entry in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
