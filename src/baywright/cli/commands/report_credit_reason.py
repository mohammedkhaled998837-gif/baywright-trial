"""The credit-reason page: which reasons the money is credited back for.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import credit_reason

REASON_HEADERS = ("REASON", "NOTES", "CREDITED", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("credit-reason")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def credit_reason_command(app: AppContext, csv_target: str | None) -> int:
    """Which reasons the money is credited back for, and how much each reason costs."""
    found = app.read(credit_reason.by_reason)
    rows = [
        [row.reason, str(row.notes), row.credited.format(), _percent(share)] for row, share in found
    ]
    if csv_target is not None:
        return emit_csv(headers=REASON_HEADERS, rows=rows, target=csv_target, label="reasons")
    if app.json_output:
        emit_json(
            {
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
            }
        )
        return 0
    if not found:
        emit_line("no credit note has been written yet")
        return 0
    emit_line(render_table(REASON_HEADERS, rows))
    top, top_share = found[0]
    emit_line(f"{len(found)} reasons, {top.reason} is {_percent(top_share)}% of the credits")
    return 0
