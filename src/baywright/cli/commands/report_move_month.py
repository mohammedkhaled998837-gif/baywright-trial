"""The movements-by-month page: how much the warehouse was handled, by kind.

Its own module because the operations reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import move_month

MOVE_HEADERS = ("MONTH", "KIND", "MOVES", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("move-month")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def move_month_command(app: AppContext, csv_target: str | None) -> int:
    """How many stock movements each month wrote, and which kind they were."""
    found = app.read(move_month.by_kind)
    rows = [[row.month, row.kind, str(row.moves), _percent(share)] for row, share in found]
    if csv_target is not None:
        return emit_csv(headers=MOVE_HEADERS, rows=rows, target=csv_target, label="months")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "months": [
                    {
                        "month": row.month,
                        "kind": row.kind,
                        "moves": row.moves,
                        "share_basis_points": share,
                    }
                    for row, share in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no stock has moved yet")
        return 0
    emit_line(render_table(MOVE_HEADERS, rows))
    top = max(found, key=lambda pair: pair[0].moves)[0]
    emit_line(f"{len(found)} rows, {top.kind} is the busiest at {top.moves} moves in a month")
    return 0
