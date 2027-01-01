"""The zero-limit page: customers allowed to owe nothing."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import partner_names
from baywright.store import partners_credit_zero


@report_group.command("partners-credit-zero")
@CSV_OPTION
@click.pass_obj
def partners_credit_zero_command(app: AppContext, csv_target: str | None) -> int:
    """Customers whose credit limit is zero, so every order fails the check."""
    found = app.read(partners_credit_zero.customers)
    return partner_names(
        app,
        found,
        csv_target,
        label="customers",
        empty="no customer is limited to zero",
        closing=f"{len(found)} customers may owe nothing",
    )
