"""The movements-by-month page: how much the warehouse was handled, by kind."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import move_month


@report_group.command("move-month")
@CSV_OPTION
@click.pass_obj
def move_month_command(app: AppContext, csv_target: str | None) -> int:
    """How many stock movements each month wrote, and which kind they were."""
    found = app.read(move_month.by_kind)

    def closing() -> str:
        top = max(found, key=lambda pair: pair[0].moves)[0]
        return f"{len(found)} rows, {top.kind} is the busiest at {top.moves} moves in a month"

    return emit_report(
        app,
        headers=("MONTH", "KIND", "MOVES", "SHARE %"),
        rows=[[row.month, row.kind, str(row.moves), percent(share)] for row, share in found],
        target=csv_target,
        label="months",
        document=lambda: {
            "count": len(found),
            "months": [
                {
                    "month": row.month,
                    "kind": row.kind,
                    "moves": row.moves,
                    "share_basis_points": share,
                }
                for row, share in found
            ],
        },
        empty="no stock has moved yet",
        closing=closing,
    )
