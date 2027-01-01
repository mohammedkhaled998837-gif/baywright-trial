"""The idle-partner page: records nothing has ever happened to."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import idle_partners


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
@CSV_OPTION
@click.pass_obj
def idle_partners_command(app: AppContext, csv_target: str | None) -> int:
    """Which partners have never ordered, been billed or paid."""
    found = app.read(idle_partners.report)
    return emit_report(
        app,
        headers=("CODE", "NAME", "ROLES", "CREATED", "LAST ACTIVITY"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="partners",
        document=lambda: {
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
        },
        empty="every partner on the books has been used",
        closing=lambda: f"{len(found)} partners with nothing recorded against them",
    )
