"""The uncapped-customers page: customers with no credit limit."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import partner_names
from baywright.store import partners_no_credit_limit


@report_group.command("partners-no-credit-limit")
@CSV_OPTION
@click.pass_obj
def partners_no_credit_limit_command(app: AppContext, csv_target: str | None) -> int:
    """Customers with no credit limit, so nothing caps what they may owe."""
    found = app.read(partners_no_credit_limit.customers)
    return partner_names(
        app,
        found,
        csv_target,
        label="customers",
        empty="every customer has a credit limit",
        closing=f"{len(found)} customers have no credit limit",
    )
