"""The handling-share page: how the handling money divides between arrivals and departures.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import handling_share

SHARE_HEADERS = ("KIND", "DOCUMENTS", "CHARGED", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("handling-share")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def handling_share_command(app: AppContext, csv_target: str | None) -> int:
    """How the handling money divides between receipts and shipments."""
    found = app.read(handling_share.shares)
    rows = [
        [row.kind, str(row.documents), row.amount.format(), _percent(share)] for row, share in found
    ]
    if csv_target is not None:
        return emit_csv(headers=SHARE_HEADERS, rows=rows, target=csv_target, label="kinds")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "kinds": [
                    {
                        "kind": row.kind,
                        "documents": row.documents,
                        "charged": row.amount.format(),
                        "share_basis_points": share,
                    }
                    for row, share in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no handling charge has been priced yet")
        return 0
    emit_line(render_table(SHARE_HEADERS, rows))
    top, top_share = found[0]
    emit_line(f"{len(found)} kinds, most of the money is {top.kind} at {_percent(top_share)}%")
    return 0
