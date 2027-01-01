"""The unreachable-customers page: customers with no email address."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import partner_names
from baywright.store import partners_no_email


@report_group.command("partners-no-email")
@CSV_OPTION
@click.pass_obj
def partners_no_email_command(app: AppContext, csv_target: str | None) -> int:
    """Customers with no email, so a bill or a reminder can only be posted or phoned."""
    found = app.read(partners_no_email.customers)
    return partner_names(
        app,
        found,
        csv_target,
        label="customers",
        empty="every customer has an email address",
        closing=f"{len(found)} customers have no email address",
    )
