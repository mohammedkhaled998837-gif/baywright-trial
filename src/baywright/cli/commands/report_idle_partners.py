"""The idle-partner page: records nothing has ever happened to.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import idle_partners

IDLE_HEADERS = ("CODE", "NAME", "ROLES", "CREATED", "LAST ACTIVITY")


def _row(entry: idle_partners.IdlePartner) -> list[str]:
    """One idle partner as a row of the page."""
    return [
        entry.code,
        entry.name,
        ", ".join(entry.roles),
        entry.created_on.isoformat(),
        "" if entry.last_activity is None else entry.last_activity.isoformat(),
    ]


@report_group.command("idle-partners")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def idle_partners_command(app: AppContext, csv_target: str | None) -> int:
    """Which partners have never ordered, been billed or paid."""
    found = app.read(idle_partners.report)
    rows = [_row(entry) for entry in found]
    if csv_target is not None:
        return emit_csv(headers=IDLE_HEADERS, rows=rows, target=csv_target, label="partners")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "partners": [
                    {
                        "code": entry.code,
                        "name": entry.name,
                        "roles": entry.roles,
                        "created": entry.created_on.isoformat(),
                        "last_activity": (
                            None if entry.last_activity is None else entry.last_activity.isoformat()
                        ),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every partner on the books has been used")
        return 0
    emit_line(render_table(IDLE_HEADERS, rows))
    emit_line(f"{len(found)} partners with nothing recorded against them")
    return 0
