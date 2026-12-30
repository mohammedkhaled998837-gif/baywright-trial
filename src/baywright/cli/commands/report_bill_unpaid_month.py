"""The unpaid-by-month page: what part of each month's billing is still unpaid.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import bill_unpaid_month

UNPAID_HEADERS = ("MONTH", "BILLED", "PAID", "UNPAID", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("bill-unpaid-month")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def bill_unpaid_month_command(app: AppContext, csv_target: str | None) -> int:
    """What part of each month's billing is still unpaid."""
    found = app.read(bill_unpaid_month.by_month)
    rows = [
        [
            month.month,
            month.billed.format(),
            month.paid.format(),
            month.unpaid.format(),
            _percent(month.share_basis_points),
        ]
        for month in found
    ]
    if csv_target is not None:
        return emit_csv(headers=UNPAID_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": month.month,
                        "billed": month.billed.format(),
                        "paid": month.paid.format(),
                        "unpaid": month.unpaid.format(),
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
    emit_line(render_table(UNPAID_HEADERS, rows))
    worst = min(found, key=lambda month: (-month.share_basis_points, month.month))
    emit_line(f"{len(found)} months, {worst.month} is {_percent(worst.share_basis_points)}% unpaid")
    return 0
