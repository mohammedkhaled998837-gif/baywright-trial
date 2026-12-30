"""The late-arrivals page: receipts posted after the day they were expected.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import receipt_expected_late

LATE_HEADERS = ("MONTH", "PROMISED", "LATE", "WORST DAYS", "LATE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("receipt-late")
@click.option(
    "--supplier",
    "supplier",
    default=None,
    help="Only one supplier's deliveries, by partner code.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def receipt_late_command(app: AppContext, supplier: str | None, csv_target: str | None) -> int:
    """Receipts posted after the day they were expected, month by month."""
    found = app.read(receipt_expected_late.by_month, supplier=supplier)
    rows = [
        [
            month.month,
            str(month.promised),
            str(month.late),
            str(month.worst_days),
            _percent(month.share_basis_points),
        ]
        for month in found
    ]
    if csv_target is not None:
        return emit_csv(headers=LATE_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": month.month,
                        "promised": month.promised,
                        "late": month.late,
                        "worst_days": month.worst_days,
                        "share_basis_points": month.share_basis_points,
                    }
                    for month in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no receipt has been promised a day and posted")
        return 0
    emit_line(render_table(LATE_HEADERS, rows))
    worst = min(found, key=lambda month: (-month.share_basis_points, month.month))
    emit_line(f"{len(found)} months, {worst.month} was {_percent(worst.share_basis_points)}% late")
    return 0
