"""The partner-roles page: how many partners the warehouse has in each role."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, percent
from baywright.store import partner_role_count


@report_group.command("partner-roles")
@CSV_OPTION
@click.pass_obj
def partner_roles_command(app: AppContext, csv_target: str | None) -> int:
    """How many partners the warehouse has in each role."""
    found = app.read(partner_role_count.by_role)

    def closing() -> str:
        top, top_share = found[0]
        return f"{len(found)} roles, most of the records are {top.role} at {percent(top_share)}%"

    return emit_report(
        app,
        headers=("ROLE", "PARTNERS", "SHARE %"),
        rows=[[row.role, str(row.partners), percent(share)] for row, share in found],
        target=csv_target,
        label="roles",
        document=lambda: {
            "count": len(found),
            "roles": [
                {"role": row.role, "partners": row.partners, "share_basis_points": share}
                for row, share in found
            ],
        },
        empty="no partner has been added yet",
        closing=closing,
    )
