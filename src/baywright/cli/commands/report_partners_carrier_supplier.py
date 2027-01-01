"""The carrier-suppliers page: one company bringing and carrying."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report_tables import partner_names
from baywright.store import partners_carrier_supplier


@report_group.command("partners-carrier-supplier")
@CSV_OPTION
@click.pass_obj
def partners_carrier_supplier_command(app: AppContext, csv_target: str | None) -> int:
    """Partners that both bring stock and carry it, which are two accounts for one company."""
    found = app.read(partners_carrier_supplier.carrier_suppliers)
    return partner_names(
        app,
        found,
        csv_target,
        label="partners",
        empty="no partner both brings and carries stock",
        closing=f"{len(found)} partners both bring and carry stock",
    )
