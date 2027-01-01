"""The void-reason page: which reasons bills are voided for."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import void_reason


@report_group.command("void-reason")
@CSV_OPTION
@click.pass_obj
def void_reason_command(app: AppContext, csv_target: str | None) -> int:
    """Which reasons bills are voided for, and what money each reason took off the book."""
    found = app.read(void_reason.by_reason)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} reasons, {top.reason} voids {percent(top_share)}% of the bills"

    return emit_report(
        app,
        headers=("REASON", "BILLS", "VOIDED", "SHARE %"),
        rows=[
            [row.reason, str(row.bills), row.voided.format(), percent(share)]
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
                    "voided": row.voided.format(),
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no bill has been voided yet",
        closing=closing,
    )
