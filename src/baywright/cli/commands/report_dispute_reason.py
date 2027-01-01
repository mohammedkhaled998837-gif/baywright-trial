"""The dispute-reason page: which reasons customers dispute bills for."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import dispute_reason


@report_group.command("dispute-reason")
@CSV_OPTION
@click.pass_obj
def dispute_reason_command(app: AppContext, csv_target: str | None) -> int:
    """Which reasons customers dispute bills for, and what money each reason holds back."""
    found = app.read(dispute_reason.by_reason)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} reasons, {top.reason} disputes {percent(top_share)}% of the bills"

    return emit_report(
        app,
        headers=("REASON", "BILLS", "DISPUTED", "SHARE %"),
        rows=[
            [row.reason, str(row.bills), row.disputed.format(), percent(share)]
            for row, share in found
        ],
        target=csv_target,
        label="reasons",
        document=lambda: {
            "count": len(found),
            "reasons": [
                {
                    "reason": row.reason,
                    "bills": row.bills,
                    "disputed": row.disputed.format(),
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no bill has been disputed yet",
        closing=closing,
    )
