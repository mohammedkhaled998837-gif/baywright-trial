"""The dispute-rate page: how many of each month's bills were argued about.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import dispute_rate

RATE_HEADERS = ("MONTH", "BILLS", "DISPUTED", "HELD", "DISPUTED %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("dispute-rate")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def dispute_rate_command(app: AppContext, csv_target: str | None) -> int:
    """How many of each month's bills were disputed, and what they held."""
    found = app.read(dispute_rate.by_month)
    rows = [
        [
            entry.month,
            str(entry.bills),
            str(entry.disputed),
            entry.held.format(),
            _percent(entry.share),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=RATE_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": entry.month,
                        "bills": entry.bills,
                        "disputed": entry.disputed,
                        "held": entry.held.format(),
                        "disputed_basis_points": entry.share,
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no bill has been issued yet")
        return 0
    emit_line(render_table(RATE_HEADERS, rows))
    disputed = sum(entry.disputed for entry in found)
    bills = sum(entry.bills for entry in found)
    emit_line(f"{bills} bills, {disputed} of them disputed")
    return 0
