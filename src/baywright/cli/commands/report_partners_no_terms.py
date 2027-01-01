"""The untimed-customers page: customers with no payment terms."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import partner_names
from baywright.store import partners_no_terms


@report_group.command("partners-no-terms")
@CSV_OPTION
@click.pass_obj
def partners_no_terms_command(app: AppContext, csv_target: str | None) -> int:
    """Customers with no agreed payment terms, so no bill of theirs can be late."""
    found = app.read(partners_no_terms.customers)
    return partner_names(
        app,
        found,
        csv_target,
        label="customers",
        empty="every customer has payment terms",
        closing=f"{len(found)} customers have no payment terms",
    )
