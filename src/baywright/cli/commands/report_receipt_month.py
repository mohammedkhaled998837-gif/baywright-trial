"""The receipt-by-month page: how many receipts arrived each month.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import receipt_month

RECEIPT_HEADERS = ("MONTH", "RECEIPTS", "POSTED", "POSTED %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("receipt-month")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def receipt_month_command(app: AppContext, csv_target: str | None) -> int:
    """How many receipts arrived each month, and how many of them were posted."""
    found = app.read(receipt_month.by_month)
    rows = [
        [
            month.month,
            str(month.receipts),
            str(month.posted),
            _percent(month.posted_share_basis_points),
        ]
        for month in found
    ]
    if csv_target is not None:
        return emit_csv(headers=RECEIPT_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": month.month,
                        "receipts": month.receipts,
                        "posted": month.posted,
                        "posted_share_basis_points": month.posted_share_basis_points,
                    }
                    for month in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no receipt has been created yet")
        return 0
    emit_line(render_table(RECEIPT_HEADERS, rows))
    worst = app.read(receipt_month.worst)
    if worst is None:
        emit_line(f"{len(found)} months, nothing has arrived")
        return 0
    share = _percent(worst.posted_share_basis_points)
    emit_line(f"{len(found)} months, {worst.month} posted {share}% of what arrived")
    return 0
