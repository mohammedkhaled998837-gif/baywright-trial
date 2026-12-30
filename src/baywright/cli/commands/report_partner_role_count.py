"""The partner-roles page: how many partners the warehouse has in each role.

Its own module because the reports in
:mod:`baywright.cli.commands.report_ops` already fill a page; the group object is imported
from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import partner_role_count

ROLE_HEADERS = ("ROLE", "PARTNERS", "SHARE %")


def _percent(basis_points: int) -> str:
    """A basis-point share as a percentage with one decimal, so the column lines up."""
    return f"{basis_points / 100:.1f}"


@report_group.command("partner-roles")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def partner_roles_command(app: AppContext, csv_target: str | None) -> int:
    """How many partners the warehouse has in each role."""
    found = app.read(partner_role_count.by_role)
    rows = [[row.role, str(row.partners), _percent(share)] for row, share in found]
    if csv_target is not None:
        return emit_csv(headers=ROLE_HEADERS, rows=rows, target=csv_target, label="roles")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "roles": [
                    {"role": row.role, "partners": row.partners, "share_basis_points": share}
                    for row, share in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no partner has been added yet")
        return 0
    emit_line(render_table(ROLE_HEADERS, rows))
    top, top_share = found[0]
    emit_line(f"{len(found)} roles, most of the records are {top.role} at {_percent(top_share)}%")
    return 0
