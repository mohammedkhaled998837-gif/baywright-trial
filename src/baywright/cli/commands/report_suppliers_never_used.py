"""The unused-suppliers page: suppliers no receipt names."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import partner_names
from baywright.store import suppliers_never_used


@report_group.command("suppliers-never-used")
@CSV_OPTION
@click.pass_obj
def suppliers_never_used_command(app: AppContext, csv_target: str | None) -> int:
    """Suppliers no receipt names, which is a relationship that may not exist."""
    found = app.read(suppliers_never_used.suppliers_without_receipts)
    return partner_names(
        app,
        found,
        csv_target,
        label="suppliers",
        empty="every supplier has been received from",
        closing=f"{len(found)} suppliers have never been received from",
    )
