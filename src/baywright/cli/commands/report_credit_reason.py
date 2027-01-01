"""The credit-reason page: which reasons the money is credited back for."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import credit_reason


@report_group.command("credit-reason")
@CSV_OPTION
@click.pass_obj
def credit_reason_command(app: AppContext, csv_target: str | None) -> int:
    """Which reasons the money is credited back for, and how much each reason costs."""
    found = app.read(credit_reason.by_reason)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} reasons, {top.reason} is {percent(top_share)}% of the credits"

    return emit_report(
        app,
        headers=("REASON", "NOTES", "CREDITED", "SHARE %"),
        rows=[
            [row.reason, str(row.notes), row.credited.format(), percent(share)]
            for row, share in found
        ],
        target=csv_target,
        label="reasons",
        document=lambda: {
            "count": len(found),
            "reasons": [
                {
                    "reason": row.reason,
                    "notes": row.notes,
                    "credited": row.credited.format(),
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no credit note has been written yet",
        closing=closing,
    )
