"""The fee-month page: what the fees added after issue came to, month by month.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import fee_month

MONTH_HEADERS = ("MONTH", "FEES", "ADDED", "BILLED", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("fee-month")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def fee_month_command(app: AppContext, csv_target: str | None) -> int:
    """What the fees added after issue came to in each month they were charged."""
    found = app.read(fee_month.by_month)
    rows = [
        [
            entry.month,
            str(entry.fees),
            entry.amount.format(),
            entry.billed.format(),
            _percent(entry.share),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=MONTH_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "total": app.read(fee_month.total).format(),
                "months": [
                    {
                        "month": entry.month,
                        "fees": entry.fees,
                        "added": entry.amount.format(),
                        "billed": entry.billed.format(),
                        "share_basis_points": entry.share,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no fee has been added after issue")
        return 0
    emit_line(render_table(MONTH_HEADERS, rows))
    total = sum(entry.amount.cents for entry in found)
    emit_line(f"{len(found)} months, {_money(total)} added after issue")
    return 0


def _money(cents: int) -> str:
    """Render a raw cents total the way every money column on this page is written."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"
