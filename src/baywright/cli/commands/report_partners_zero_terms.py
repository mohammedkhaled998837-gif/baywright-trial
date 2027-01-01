"""The zero-terms page: customers given no days to pay."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import partner_names
from baywright.store import partners_zero_terms


@report_group.command("partners-zero-terms")
@CSV_OPTION
@click.pass_obj
def partners_zero_terms_command(app: AppContext, csv_target: str | None) -> int:
    """Customers whose terms are zero days, so every bill is late the next morning."""
    found = app.read(partners_zero_terms.customers)
    return partner_names(
        app,
        found,
        csv_target,
        label="customers",
        empty="no customer is on zero days",
        closing=f"{len(found)} customers are on zero days",
    )
