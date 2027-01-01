"""The dispute-rate page: how many of each month's bills were argued about."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import dispute_rate


@report_group.command("dispute-rate")
@CSV_OPTION
@click.pass_obj
def dispute_rate_command(app: AppContext, csv_target: str | None) -> int:
    """How many of each month's bills were disputed, and what they held."""
    found = app.read(dispute_rate.by_month)

    def closing() -> str:
        disputed = sum(entry.disputed for entry in found)
        bills = sum(entry.bills for entry in found)
        return f"{bills} bills, {disputed} of them disputed"

    return emit_report(
        app,
        headers=("MONTH", "BILLS", "DISPUTED", "HELD", "DISPUTED %"),
        rows=[
            [
                entry.month,
                str(entry.bills),
                str(entry.disputed),
                entry.held.format(),
                percent(entry.share),
            ]
            for entry in found
        ],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "months": [
                {
                    "month": entry.month,
                    "bills": entry.bills,
                    "disputed": entry.disputed,
                    "held": entry.held.format(),
                    "disputed_basis_points": entry.share,
                }
                for entry in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
