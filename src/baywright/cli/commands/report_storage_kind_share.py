"""The storage-kind page: how the storage money divides between kinds of place.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import storage_kind_share

KIND_HEADERS = ("KIND", "CHARGES", "CHARGED", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("storage-kind")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def storage_kind_command(app: AppContext, csv_target: str | None) -> int:
    """How the storage money divides between the kinds of place it is stored in."""
    found = app.read(storage_kind_share.by_kind)
    rows = [
        [row.kind, str(row.charges), row.amount.format(), _percent(share)] for row, share in found
    ]
    if csv_target is not None:
        return emit_csv(headers=KIND_HEADERS, rows=rows, target=csv_target, label="kinds")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "kinds": [
                    {
                        "kind": row.kind,
                        "charges": row.charges,
                        "charged": row.amount.format(),
                        "share_basis_points": share,
                    }
                    for row, share in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no storage charge has been priced yet")
        return 0
    emit_line(render_table(KIND_HEADERS, rows))
    top, top_share = found[0]
    emit_line(f"{len(found)} kinds, most of the rent is {top.kind} at {_percent(top_share)}%")
    return 0
