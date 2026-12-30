"""The expiry-by-month page: how many units go off in each month.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import expiry_month

EXPIRY_HEADERS = ("MONTH", "LOTS", "UNITS", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("expiry-month")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def expiry_month_command(app: AppContext, csv_target: str | None) -> int:
    """How many units are due to expire in each month."""
    found = app.read(expiry_month.by_month)
    rows = [[row.month, str(row.lots), str(row.units), _percent(share)] for row, share in found]
    if csv_target is not None:
        return emit_csv(headers=EXPIRY_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": row.month,
                        "lots": row.lots,
                        "units": row.units,
                        "share_basis_points": share,
                    }
                    for row, share in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("nothing on the shelves carries an expiry day")
        return 0
    emit_line(render_table(EXPIRY_HEADERS, rows))
    top, top_share = found[0]
    emit_line(f"{len(found)} months, {top.month} carries {_percent(top_share)}% of the stock")
    return 0
