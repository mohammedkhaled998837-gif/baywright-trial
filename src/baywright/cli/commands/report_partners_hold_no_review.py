"""The open-ended-holds page: customers held with no day to look again.

Its own module because the partner reports in :mod:`baywright.cli.commands.report_partner`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import partners_hold_no_review

EMPTY_HEADERS = ("CODE", "NAME", "HELD AT", "REASON")


@report_group.command("partners-hold-no-review")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def partners_hold_no_review_command(app: AppContext, csv_target: str | None) -> int:
    """Customers on hold with no review date, which is a hold nobody revisits."""
    found = app.read(partners_hold_no_review.holds_without_review)
    rows = [[row.code, row.name, row.held_at, row.reason] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="holds")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found:
        emit_line("every hold has a day to look at it again")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} holds have no review date")
    return 0
