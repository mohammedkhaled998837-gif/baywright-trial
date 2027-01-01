"""The void-rate page: how many of the bills issued were cancelled."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import void_rate


@report_group.command("void-rate")
@CSV_OPTION
@click.pass_obj
def void_rate_command(app: AppContext, csv_target: str | None) -> int:
    """How many bills each month issued and how many were cancelled."""
    found = app.read(void_rate.by_month)

    def closing() -> str:
        voided = sum(entry.voided for entry in found)
        issued = sum(entry.issued for entry in found)
        return f"{issued} bills issued, {voided} of them cancelled"

    return emit_report(
        app,
        headers=("MONTH", "ISSUED", "VOIDED", "CHARGED", "VOIDED %"),
        rows=[
            [
                entry.month,
                str(entry.issued),
                str(entry.voided),
                entry.charged.format(),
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
                    "issued": entry.issued,
                    "voided": entry.voided,
                    "charged": entry.charged.format(),
                    "voided_basis_points": entry.share,
                }
                for entry in found
            ],
        },
        empty="no bill has been issued yet",
        closing=closing,
    )
