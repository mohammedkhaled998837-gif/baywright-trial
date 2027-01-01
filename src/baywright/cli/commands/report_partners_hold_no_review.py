"""The open-ended-holds page: customers held with no day to look again."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import partners_hold_no_review


@report_group.command("partners-hold-no-review")
@CSV_OPTION
@click.pass_obj
def partners_hold_no_review_command(app: AppContext, csv_target: str | None) -> int:
    """Customers on hold with no review date, which is a hold nobody revisits."""
    found = app.read(partners_hold_no_review.holds_without_review)
    return emit_report(
        app,
        headers=("CODE", "NAME", "HELD AT", "REASON"),
        rows=[[row.code, row.name, row.held_at, row.reason] for row in found],
        target=csv_target,
        label="holds",
        document=lambda: {
            "count": len(found),
            "holds": [
                {
                    "code": row.code,
                    "name": row.name,
                    "held_at": row.held_at,
                    "reason": row.reason,
                }
                for row in found
            ],
        },
        empty="every hold has a day to look at it again",
        closing=lambda: f"{len(found)} holds have no review date",
    )
