"""The void-by-month page: how many bills each month lost to a void.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import void_month

VOID_HEADERS = ("MONTH", "ISSUED", "VOIDED", "LOST", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("void-month")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def void_month_command(app: AppContext, csv_target: str | None) -> int:
    """How many bills each month lost to a void, and what money came off the book."""
    found = app.read(void_month.by_month)
    rows = [
        [
            month.month,
            str(month.issued),
            str(month.voided),
            month.lost.format(),
            _percent(month.share_basis_points),
        ]
        for month in found
    ]
    if csv_target is not None:
        return emit_csv(headers=VOID_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": month.month,
                        "issued": month.issued,
                        "voided": month.voided,
                        "lost": month.lost.format(),
                        "share_basis_points": month.share_basis_points,
                    }
                    for month in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(VOID_HEADERS, rows))
    worst = app.read(void_month.worst)
    if worst is None:
        emit_line(f"{len(found)} months, no bill has been voided")
        return 0
    share = _percent(worst.share_basis_points)
    emit_line(f"{len(found)} months, {worst.month} voided {share}% of its bills")
    return 0
