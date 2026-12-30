"""The payment-day page: which day of the week the money arrives on.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import payment_day

DAY_HEADERS = ("DAY", "PAYMENTS", "RECEIVED", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("payment-day")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def payment_day_command(app: AppContext, csv_target: str | None) -> int:
    """What arrived on each weekday, Monday first."""
    found = app.read(payment_day.by_day)
    rows = [
        [row.day, str(row.payments), row.amount.format(), _percent(share)] for row, share in found
    ]
    if csv_target is not None:
        return emit_csv(headers=DAY_HEADERS, rows=rows, target=csv_target, label="days")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "days": [
                    {
                        "day": row.day,
                        "payments": row.payments,
                        "received": row.amount.format(),
                        "share_basis_points": share,
                    }
                    for row, share in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no payment has been received yet")
        return 0
    emit_line(render_table(DAY_HEADERS, rows))
    best = max(found, key=lambda pair: pair[0].amount.cents)
    emit_line(f"{len(found)} days, the most money arrives on {best[0].day}")
    return 0
