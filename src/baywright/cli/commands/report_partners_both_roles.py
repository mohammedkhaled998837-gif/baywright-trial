"""The both-sides page: one partner that is a supplier and a customer."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import partner_names
from baywright.store import partners_both_roles


@report_group.command("partners-both-roles")
@CSV_OPTION
@click.pass_obj
def partners_both_roles_command(app: AppContext, csv_target: str | None) -> int:
    """Partners on both sides of the book, whose two balances are never netted."""
    found = app.read(partners_both_roles.partners_on_both_sides)
    return partner_names(
        app,
        found,
        csv_target,
        label="partners",
        empty="no partner is on both sides of the book",
        closing=f"{len(found)} partners are both a supplier and a customer",
    )
